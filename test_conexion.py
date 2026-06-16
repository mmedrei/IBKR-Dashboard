from ib_async import IB

ib = IB()
ib.connect('127.0.0.1', 4001, clientId=1)

print("Conexion exitosa!")
print("Hora del servidor:", ib.reqCurrentTime())

# Cuentas disponibles
print("\nCuentas disponibles:", ib.managedAccounts())

ib.disconnect()
print("\nDesconectado correctamente.")