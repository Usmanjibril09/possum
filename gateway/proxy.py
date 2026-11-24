# gateway/proxy.py -- passthrough Modbus/TCP gateway with logging
import asyncio, time, csv

PLC = ("127.0.0.1", 5020)
LISTEN = ("127.0.0.1", 5021)
log = csv.writer(open("logs/gateway_log.csv", "a", newline=""))

async def handle(cr, cw):
    pr, pw = await asyncio.open_connection(*PLC)
    try:
        while True:
            req = await cr.read(260)
            if not req:
                break
            t0 = time.perf_counter()
            pw.write(req); await pw.drain()
            resp = await pr.read(260)
            ms = (time.perf_counter() - t0) * 1000
            fc = req[7] if len(req) > 7 else -1   # Modbus function code
            log.writerow([time.time(), fc, req.hex(), resp.hex(), f"{ms:.3f}"])
            print(f"fc={fc}  latency={ms:.2f} ms")
            cw.write(resp); await cw.drain()
    finally:
        pw.close(); cw.close()

async def main():
    server = await asyncio.start_server(handle, *LISTEN)
    print("Gateway listening on 5021 -> PLC 5020")
    await server.serve_forever()

asyncio.run(main())
