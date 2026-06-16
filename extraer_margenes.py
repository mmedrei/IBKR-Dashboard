from ib_async import IB, util

# Suprimir warnings inofensivos en la consola
util.logToConsole(level='ERROR')

ib = IB()
ib.connect('127.0.0.1', 4001, clientId=1)

print("=" * 60)
print("RESUMEN DE MARGENES - IBKR")
print("=" * 60)

# Pedir resumen de cuenta completo
account_values = ib.accountSummary()

# Campos que nos interesan para el dashboard
campos_clave = [
    'NetLiquidation',
    'TotalCashValue',
    'BuyingPower',
    'ExcessLiquidity',
    'InitMarginReq',
    'MaintMarginReq',
    'LookAheadInitMarginReq',
    'LookAheadMaintMarginReq',
    'LookAheadAvailableFunds',
    'LookAheadExcessLiquidity',
    'AvailableFunds',
    'GrossPositionValue',
    'Cushion',
]

# Mostrar solo los campos relevantes
for av in account_values:
    if av.tag in campos_clave:
        print(f"{av.tag:30s} {av.value:>15s} {av.currency}")

print("=" * 60)
ib.disconnect()