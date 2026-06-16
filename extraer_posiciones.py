from ib_async import IB, util

util.logToConsole(level='ERROR')

ib = IB()
ib.connect('127.0.0.1', 4001, clientId=1)

print("=" * 80)
print("POSICIONES ABIERTAS")
print("=" * 80)

# Pedir posiciones
positions = ib.positions()

if not positions:
    print("No hay posiciones abiertas.")
else:
    for pos in positions:
        contract = pos.contract
        print(f"\nTicker:     {contract.symbol}")
        print(f"Tipo:       {contract.secType}")
        if contract.secType == 'OPT':
            print(f"Strike:     {contract.strike}")
            print(f"Vencimiento:{contract.lastTradeDateOrContractMonth}")
            print(f"Tipo opcion:{contract.right}")
        print(f"Cantidad:   {pos.position}")
        print(f"Precio avg: {pos.avgCost:.2f}")

# Pedir también el portfolio (incluye P&L y valor de mercado)
print("\n" + "=" * 80)
print("PORTFOLIO CON P&L")
print("=" * 80)

portfolio = ib.portfolio()
for item in portfolio:
    print(f"\n{item.contract.symbol:8s} | "
          f"Pos: {item.position:>6.0f} | "
          f"Mkt Value: {item.marketValue:>10.2f} | "
          f"Unrealized P&L: {item.unrealizedPNL:>10.2f}")

ib.disconnect()