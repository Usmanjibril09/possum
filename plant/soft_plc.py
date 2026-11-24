# plant/soft_plc.py  -- a simple simulated PLC controlling a water tank
import asyncio
from pymodbus.server import StartAsyncTcpServer
from pymodbus.datastore import (ModbusSlaveContext, ModbusServerContext,
                                ModbusSequentialDataBlock)

# Registers: 0 = tank level, 1 = setpoint, 2 = valve opening
block = ModbusSequentialDataBlock(0, [0] * 100)
store = ModbusSlaveContext(hr=block)
context = ModbusServerContext(slaves=store, single=True)
store.setValues(3, 0, [50, 60, 0])   # start: level 50, setpoint 60

level = 50.0

async def control_loop():
    global level
    while True:
        setpoint = store.getValues(3, 1, 1)[0]
        valve = max(0, min(100, 2.0 * (setpoint - level)))  # PLC logic
        level = level + 0.05 * valve - 0.03 * level         # tank physics
        store.setValues(3, 0, [int(level), int(setpoint), int(valve)])
        print(f"level={level:.1f}  setpoint={setpoint}  valve={valve:.0f}")
        await asyncio.sleep(1.0)

async def main():
    asyncio.create_task(control_loop())
    await StartAsyncTcpServer(context=context, address=("127.0.0.1", 5020))

asyncio.run(main())
