"""POSSUM gateway. Usage: python src/possum.py gateway | attack"""
import sys, asyncio, time, struct, csv, yaml
C = yaml.safe_load(open("configs/config.yaml")); N, P = C["network"], C["possum"]
CMD = set(C["plant"]["commands"].values())
SP = {C["plant"]["setpoints"][k]: v for k, v in P["safe_setpoints"].items()}
CTRL = C["trace_recording"]["control_register"]

def sentinel(fc, addr, vals):
    """Rule-based Sentinel: returns attack confidence in [0, 1]."""
    if fc not in (6, 16): return 0.0
    c = 0.0
    for i, v in enumerate(vals):
        a = addr + i
        if a == CTRL: c = max(c, 1.0)                                  # harness register
        elif a in CMD: c = max(c, 0.9)                                 # direct actuator forcing
        elif a in SP and not SP[a][0] <= v <= SP[a][1]: c = max(c, 0.9)  # unsafe setpoint
        elif a not in SP: c = max(c, 0.5)                              # write to unexpected register
    return c

class Persona:
    def __init__(s): s.state, s.t, s.twin = "NORMAL", time.time(), {}
    def go(s, new):
        print(f"[{time.strftime('%X')}] {s.state} -> {new}", flush=True); s.state, s.t = new, time.time()
    def tick(s):
        el = time.time() - s.t
        if s.state == "COMPLIANT" and el > P["compliant_s"]: s.go("DYING")
        elif s.state == "DYING" and el > P["dying_s"]: s.go("DEAD")
    def update(s, c):
        th = C["sentinel"]
        if s.state in ("NORMAL", "WATCHFUL") and c >= th["theta_compliant"]: s.go("COMPLIANT"); return True
        if s.state == "NORMAL" and c >= th["theta_watchful"]: s.go("WATCHFUL")
        return False

def parse(req):
    tid, _, _, uid, fc = struct.unpack(">HHHBB", req[:8]); d = req[8:]
    addr = struct.unpack(">H", d[:2])[0] if len(d) >= 2 else 0
    if fc == 6: vals = [struct.unpack(">H", d[2:4])[0]]
    elif fc == 16: q = struct.unpack(">H", d[2:4])[0]; vals = list(struct.unpack(f">{q}H", d[5:5+2*q]))
    elif fc in (3, 4): vals = [struct.unpack(">H", d[2:4])[0]]          # quantity
    else: vals = []
    return tid, uid, fc, addr, vals

def reply(tid, uid, pdu): return struct.pack(">HHHB", tid, 0, len(pdu) + 1, uid) + pdu

async def snapshot(pr, pw, uid):
    """Copy PLC registers 0-29 into the twin at COMPLIANT entry (placeholder twin)."""
    pw.write(reply(0xFFFF, uid, struct.pack(">BHH", 3, 0, 30))); await pw.drain()
    r = await pr.read(260); n = r[8]
    return dict(enumerate(struct.unpack(f">{n//2}H", r[9:9+n])))


sys.path.insert(0, "src")
class Twin:
    """Live physics twin (interim; replaced by Consistent Decoy at M6 (Models trained))."""
    def __init__(s, snap):
        import numpy as np; from data import Boiler
        s.b = Boiler(np.random.default_rng(), {"LEVEL_SP": snap.get(20, 50), "PRESS_SP": snap.get(21, 80)})
        s.b.level, s.b.press = float(snap.get(0, 50)), float(snap.get(1, 80))
        s.regs, s.t = dict(snap), time.time()
        s.cmd = {v: k for k, v in C["plant"]["commands"].items()}
    def write(s, a, v):
        if a == 20: s.b.sp["LEVEL_SP"] = v
        elif a == 21: s.b.sp["PRESS_SP"] = v
        elif a in s.cmd: s.b.force[s.cmd[a]] = v
        s.regs[a] = v
    def read(s, a):
        n = int(time.time() - s.t)
        for _ in range(n):
            meas, _, _ = s.b.step()
            for i, x in enumerate(meas): s.regs[i] = int(max(0, min(65535, round(x))))
        s.t += n
        return s.regs.get(a, 0)

PER = Persona(); LOG = csv.writer(open("logs/possum_log.csv", "a", newline=""))

async def handle(cr, cw):
    pr, pw = await asyncio.open_connection(N["host"], N["plc_port"])
    try:
        while True:
            req = await cr.read(260)
            if not req: break
            PER.tick(); tid, uid, fc, addr, vals = parse(req); c = sentinel(fc, addr, vals)
            if PER.update(c): PER.twin = Twin(await snapshot(pr, pw, uid))
            st = PER.state; LOG.writerow([time.time(), st, fc, addr, vals, c])
            if st == "DEAD": await asyncio.sleep(3600); continue           # feign F2 (Hang)
            if st == "DYING":                                              # feign F4 (Exception storm)
                cw.write(reply(tid, uid, bytes([fc | 0x80, 4]))); await cw.drain(); continue
            if st == "COMPLIANT":                                          # shadow mode
                if fc in (6, 16):
                    for i, v in enumerate(vals): PER.twin.write(addr + i, v)
                    pdu = req[7:12] if fc == 6 else req[7:12]
                else:
                    q = vals[0]; regs = [PER.twin.read(addr + i) for i in range(q)]
                    pdu = struct.pack(f">BB{q}H", fc, 2*q, *regs)
                await asyncio.sleep(0.0008)                                # match normal ok latency
                cw.write(reply(tid, uid, pdu)); await cw.drain(); continue
            pw.write(req); await pw.drain(); cw.write(await pr.read(260)); await cw.drain()
    except (ConnectionError, asyncio.IncompleteReadError): pass
    finally: pw.close(); cw.close()

async def gateway():
    srv = await asyncio.start_server(handle, N["host"], N["gateway_port"])
    print(f"POSSUM gateway {N['gateway_port']} -> PLC {N['plc_port']} | state NORMAL", flush=True)
    await srv.serve_forever()

def attack():
    """Test attacker S1 (Setpoint manipulation): LEVEL_SP -> 85 via the gateway, then watch."""
    from pymodbus.client import ModbusTcpClient
    import logging; logging.getLogger("pymodbus").setLevel(logging.CRITICAL)
    gw = ModbusTcpClient(N["host"], port=N["gateway_port"], timeout=1.0, retries=0); gw.connect()
    plc = ModbusTcpClient(N["host"], port=N["plc_port"], timeout=1.0, retries=0); plc.connect()
    print("write LEVEL_SP=85:", gw.write_register(20, 85, slave=1))
    for t in range(0, 45, 3):
        r = gw.read_holding_registers(0, 1, slave=1); s = plc.read_holding_registers(20, 1, slave=1)
        seen = r.registers[0] if not r.isError() else f"ERROR {getattr(r,'exception_code','timeout')}"
        print(f"t={t:2d}s attacker sees LEVEL={seen} | real PLC LEVEL_SP={s.registers[0]}", flush=True)
        time.sleep(3)

if __name__ == "__main__":
    {"gateway": lambda: asyncio.run(gateway()), "attack": attack}[sys.argv[1]]()
