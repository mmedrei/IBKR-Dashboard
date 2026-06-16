"""
Extrae cartera IBKR, detecta estructuras combinadas y genera JSON
para alimentar el dashboard HTML.
"""

from ib_async import IB, util
from collections import defaultdict
from datetime import datetime
import json
import os

util.logToConsole(level='ERROR')

# ════════════════════════════════════════════════════════════════════════
# 1. CONEXIÓN
# ════════════════════════════════════════════════════════════════════════
ib = IB()
ib.connect('127.0.0.1', 4001, clientId=1)

# ════════════════════════════════════════════════════════════════════════
# 2. RESUMEN DE CUENTA
# ════════════════════════════════════════════════════════════════════════
account_values = ib.accountSummary()
account_id = ib.managedAccounts()[0]

cuenta = {}
campos = [
    'NetLiquidation', 'TotalCashValue', 'BuyingPower', 'ExcessLiquidity',
    'InitMarginReq', 'MaintMarginReq', 'LookAheadInitMarginReq',
    'LookAheadMaintMarginReq', 'AvailableFunds', 'GrossPositionValue',
    'Cushion',
]
for av in account_values:
    if av.tag in campos:
        try:
            cuenta[av.tag] = float(av.value)
        except ValueError:
            cuenta[av.tag] = av.value

# Ratios calculados
cuenta['ratio_uso_margen']      = cuenta['LookAheadInitMarginReq'] / cuenta['NetLiquidation']
cuenta['margen_disponible_50']  = cuenta['NetLiquidation'] * 0.50 - cuenta['LookAheadInitMarginReq']
cuenta['margen_disponible_65']  = cuenta['NetLiquidation'] * 0.65 - cuenta['LookAheadInitMarginReq']
cuenta['currency'] = 'EUR'

# ════════════════════════════════════════════════════════════════════════
# 3. POSICIONES INDIVIDUALES
# ════════════════════════════════════════════════════════════════════════
portfolio = ib.portfolio()
posiciones = []

for item in portfolio:
    c = item.contract
    sectype = c.secType

    pos = {
        'symbol':         c.symbol,
        'sectype':        sectype,
        'position':       item.position,
        'avg_cost':       round(item.averageCost, 4),
        'market_value':   round(item.marketValue, 2),
        'market_price':   round(item.marketPrice, 4),
        'unrealized_pnl': round(item.unrealizedPNL, 2),
        'realized_pnl':   round(item.realizedPNL, 2),
    }

    if sectype == 'OPT':
        pos['strike'] = c.strike
        pos['expiry'] = c.lastTradeDateOrContractMonth
        pos['right']  = c.right  # 'C' o 'P'
        pos['multiplier'] = int(c.multiplier) if c.multiplier else 100
        # Estimación de margen para opciones cortas (Reg-T approx)
        if item.position < 0:
            if c.right == 'C':
                # Short Call: 20% del subyacente − OTM amount + premium
                pos['margin_estimated'] = abs(item.marketValue) + abs(item.position) * c.strike * 0.20 * 100
            else:
                # Short Put: similar
                pos['margin_estimated'] = abs(item.marketValue) + abs(item.position) * c.strike * 0.20 * 100
        else:
            pos['margin_estimated'] = 0  # opciones largas no requieren margen
    else:
        # Acciones: ~25% margen (Reg-T)
        pos['margin_estimated'] = abs(item.marketValue) * 0.25

    posiciones.append(pos)

# ════════════════════════════════════════════════════════════════════════
# 4. DETECCIÓN DE ESTRUCTURAS POR SUBYACENTE
# ════════════════════════════════════════════════════════════════════════
def detectar_estructura(patas):
    """
    Recibe la lista de patas de un mismo subyacente y devuelve
    el tipo de estructura detectada.
    """
    n = len(patas)
    stocks = [p for p in patas if p['sectype'] == 'STK']
    calls  = [p for p in patas if p['sectype'] == 'OPT' and p['right'] == 'C']
    puts   = [p for p in patas if p['sectype'] == 'OPT' and p['right'] == 'P']

    short_calls = [p for p in calls if p['position'] < 0]
    long_calls  = [p for p in calls if p['position'] > 0]
    short_puts  = [p for p in puts  if p['position'] < 0]
    long_puts   = [p for p in puts  if p['position'] > 0]

    has_stock = len(stocks) > 0

    # ─── Acciones puras ───
    if n == 1 and has_stock:
        return "Acciones (largo)"

    # ─── Covered Call simple ───
    if has_stock and len(short_calls) == 1 and not long_calls and not puts:
        return "Covered Call"

    # ─── PMCC (Poor Man's Covered Call) ───
    if not has_stock and len(long_calls) == 1 and len(short_calls) == 1 and not puts:
        lc = long_calls[0]
        sc = short_calls[0]
        if lc['expiry'] > sc['expiry'] and lc['strike'] < sc['strike']:
            return "PMCC"

    # ─── Collar ───
    if has_stock and len(short_calls) == 1 and len(long_puts) == 1:
        return "Collar"

    # ─── Risk Reversal sintético (long call + short put) ───
    if not has_stock and len(long_calls) >= 1 and len(short_puts) >= 1 \
       and not short_calls and not long_puts:
        return "Risk Reversal alcista"

    # ─── Bull Call Spread ───
    if not has_stock and len(long_calls) == 1 and len(short_calls) == 1 \
       and not puts and long_calls[0]['expiry'] == short_calls[0]['expiry']:
        if long_calls[0]['strike'] < short_calls[0]['strike']:
            return "Bull Call Spread"

    # ─── Bear Call Spread ───
    if not has_stock and len(long_calls) == 1 and len(short_calls) == 1 \
       and not puts and long_calls[0]['expiry'] == short_calls[0]['expiry']:
        if long_calls[0]['strike'] > short_calls[0]['strike']:
            return "Bear Call Spread"

    # ─── Bear Put / Bull Put Spread ───
    if not has_stock and not calls and len(long_puts) == 1 and len(short_puts) == 1:
        if long_puts[0]['expiry'] == short_puts[0]['expiry']:
            if long_puts[0]['strike'] > short_puts[0]['strike']:
                return "Bear Put Spread"
            else:
                return "Bull Put Spread"

    # ─── Estructura compleja (no clasificada) ───
    desc = []
    if has_stock:    desc.append(f"{sum(p['position'] for p in stocks):.0f} sh")
    if long_calls:   desc.append(f"+{len(long_calls)}C")
    if short_calls:  desc.append(f"-{len(short_calls)}C")
    if long_puts:    desc.append(f"+{len(long_puts)}P")
    if short_puts:   desc.append(f"-{len(short_puts)}P")
    return "Estructura compleja: " + " ".join(desc)


# Agrupar por subyacente
grupos = defaultdict(list)
for p in posiciones:
    grupos[p['symbol']].append(p)

estructuras = []
for symbol in sorted(grupos.keys()):
    patas = grupos[symbol]
    estructura_tipo = detectar_estructura(patas)
    pnl_total       = sum(p['unrealized_pnl'] for p in patas)
    mkt_value_total = sum(p['market_value'] for p in patas)
    margen_total    = sum(p['margin_estimated'] for p in patas)

    estructuras.append({
        'symbol':         symbol,
        'tipo':           estructura_tipo,
        'n_patas':        len(patas),
        'market_value':   round(mkt_value_total, 2),
        'unrealized_pnl': round(pnl_total, 2),
        'margen_estimado': round(margen_total, 2),
        'patas':          patas,
    })

# ════════════════════════════════════════════════════════════════════════
# 5. CONSTRUCCIÓN DEL JSON FINAL
# ════════════════════════════════════════════════════════════════════════
output = {
    'account_id':   account_id,
    'timestamp':    datetime.now().isoformat(),
    'cuenta':       cuenta,
    'posiciones':   posiciones,
    'estructuras':  estructuras,
    'totales': {
        'n_posiciones':  len(posiciones),
        'n_subyacentes': len(estructuras),
        'pnl_total':     round(sum(p['unrealized_pnl'] for p in posiciones), 2),
        'margen_total_estimado': round(sum(p['margin_estimated'] for p in posiciones), 2),
    }
}

# Guardar JSON
ruta = os.path.join(os.path.dirname(__file__), 'datos_cartera.json')
with open(ruta, 'w', encoding='utf-8') as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

# ════════════════════════════════════════════════════════════════════════
# 6. RESUMEN EN CONSOLA
# ════════════════════════════════════════════════════════════════════════
print("=" * 80)
print("JSON GENERADO CORRECTAMENTE")
print("=" * 80)
print(f"Ruta:               {ruta}")
print(f"Account ID:         {account_id}")
print(f"NLV:                €{cuenta['NetLiquidation']:.2f}")
print(f"LA Initial Margin:  €{cuenta['LookAheadInitMarginReq']:.2f}")
print(f"Ratio uso margen:   {cuenta['ratio_uso_margen']*100:.1f}%")
print(f"Posiciones:         {output['totales']['n_posiciones']}")
print(f"Subyacentes:        {output['totales']['n_subyacentes']}")
print(f"P&L total:          €{output['totales']['pnl_total']:.2f}")

print("\n" + "─" * 80)
print("ESTRUCTURAS DETECTADAS")
print("─" * 80)
print(f"{'Symbol':<8} {'Tipo':<32} {'Patas':>6} {'Mkt Value':>12} {'P&L':>10}")
print("─" * 80)
for e in estructuras:
    print(f"{e['symbol']:<8} {e['tipo']:<32} {e['n_patas']:>6} "
          f"{e['market_value']:>12.2f} {e['unrealized_pnl']:>10.2f}")

ib.disconnect()
print("\n✓ Desconectado.")