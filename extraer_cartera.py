"""
Extrae datos detallados de la cartera IBKR via TWS Gateway.
Muestra cada posición con valor de mercado, P&L y margen estimado.
"""

from ib_async import IB, util

util.logToConsole(level='ERROR')

# ── CONEXIÓN ──
ib = IB()
ib.connect('127.0.0.1', 4001, clientId=1)

# ── RESUMEN DE CUENTA ──
print("=" * 90)
print("RESUMEN DE CUENTA")
print("=" * 90)

account_values = ib.accountSummary()
campos_clave = {
    'NetLiquidation':           'NLV',
    'TotalCashValue':           'Cash',
    'BuyingPower':              'Buying Power',
    'ExcessLiquidity':          'Excess Liquidity',
    'InitMarginReq':            'Initial Margin',
    'MaintMarginReq':           'Maint. Margin',
    'LookAheadInitMarginReq':   'LA Initial Margin',
    'LookAheadMaintMarginReq':  'LA Maint. Margin',
    'AvailableFunds':           'Available Funds',
    'GrossPositionValue':       'Gross Position Value',
    'Cushion':                  'Cushion',
}

datos_cuenta = {}
for av in account_values:
    if av.tag in campos_clave:
        datos_cuenta[av.tag] = {
            'label':    campos_clave[av.tag],
            'value':    av.value,
            'currency': av.currency
        }

for tag, info in datos_cuenta.items():
    print(f"  {info['label']:25s} {info['value']:>15s} {info['currency']}")

# ── PORTFOLIO CON P&L ──
print("\n" + "=" * 90)
print("DETALLE POR POSICIÓN")
print("=" * 90)

portfolio = ib.portfolio()

# Cabecera de tabla
print(f"\n{'Subyacente':<10} {'Tipo':<6} {'Strike':>8} {'Venc.':<10} {'CP':<2} "
      f"{'Pos':>5} {'Mkt Value':>12} {'P&L':>10}")
print("-" * 90)

# Ordenar por subyacente para agrupar visualmente
portfolio_sorted = sorted(portfolio, key=lambda x: (x.contract.symbol, x.contract.secType))

posiciones_data = []
for item in portfolio_sorted:
    c = item.contract
    symbol = c.symbol
    sectype = c.secType

    if sectype == 'OPT':
        strike = f"{c.strike:.2f}"
        venc = c.lastTradeDateOrContractMonth
        # Formatear venc YYYYMMDD → YY-MM-DD
        venc_fmt = f"{venc[2:4]}-{venc[4:6]}-{venc[6:8]}" if len(venc) == 8 else venc
        cp = c.right  # C o P
    else:
        strike = '-'
        venc_fmt = '-'
        cp = '-'

    print(f"{symbol:<10} {sectype:<6} {strike:>8} {venc_fmt:<10} {cp:<2} "
          f"{item.position:>5.0f} {item.marketValue:>12.2f} {item.unrealizedPNL:>10.2f}")

    posiciones_data.append({
        'symbol':      symbol,
        'sectype':     sectype,
        'strike':      c.strike if sectype == 'OPT' else None,
        'expiry':      c.lastTradeDateOrContractMonth if sectype == 'OPT' else None,
        'right':       c.right if sectype == 'OPT' else None,
        'position':    item.position,
        'avg_cost':    item.averageCost,
        'market_value': item.marketValue,
        'unrealized_pnl': item.unrealizedPNL,
        'realized_pnl': item.realizedPNL,
    })

# ── RESUMEN AGREGADO POR SUBYACENTE ──
print("\n" + "=" * 90)
print("AGREGADO POR SUBYACENTE")
print("=" * 90)

from collections import defaultdict
agregado = defaultdict(lambda: {'n_patas': 0, 'mkt_value': 0, 'pnl': 0})

for p in posiciones_data:
    agregado[p['symbol']]['n_patas'] += 1
    agregado[p['symbol']]['mkt_value'] += p['market_value']
    agregado[p['symbol']]['pnl'] += p['unrealized_pnl']

print(f"\n{'Subyacente':<10} {'Patas':>6} {'Mkt Value':>12} {'P&L total':>12}")
print("-" * 50)
for sym in sorted(agregado.keys()):
    a = agregado[sym]
    print(f"{sym:<10} {a['n_patas']:>6} {a['mkt_value']:>12.2f} {a['pnl']:>12.2f}")

print(f"\nTotal posiciones extraídas: {len(posiciones_data)}")
print(f"Total subyacentes únicos:   {len(agregado)}")

ib.disconnect()
print("\n✓ Desconectado correctamente.")