"""POSSUM data generation: D1 (Soft-PLC plant data).
Usage: python src/data.py normal | attacks | benign | all"""
import sys, yaml, numpy as np, pandas as pd
from pathlib import Path

C = yaml.safe_load(open("configs/config.yaml"))
_o = int(__import__("os").environ.get("POSSUM_PORT_OFFSET", 0)); [C["network"].__setitem__(k, C["network"][k] + _o) for k in ("plc_port", "gateway_port", "operator_port")]
OUT = Path(C["paths"]["data"]); OUT.mkdir(exist_ok=True)
RESP = list(C["plant"]["responses"])          # 10 response tags
CMDS = list(C["plant"]["commands"])           # PCV_D, FCV_D, LCV_D
LIM = C["plant"]["safety_limits"]; NZ = C["plant"]["noise"]

class Boiler:
    """HAI-like drum boiler with PLC control logic (PI loops) and sensor-noise model."""
    def __init__(s, rng, sp):
        s.rng, s.sp = rng, dict(sp)
        s.level, s.press, s.temp = sp["LEVEL_SP"], sp["PRESS_SP"], 60 + sp["PRESS_SP"]
        s.pos = {"PCV_D": 40., "FCV_D": 30., "LCV_D": 30.}
        s.heater, s.iL, s.iP, s.trip = 50., 0., 0., False
        s.pcv0, s.lcv0 = 40., 30.        # operator-set demands (excitation)
        s.ar = np.zeros(len(RESP))
        s.force = {}                           # attacker overrides: tag -> value

    def step(s):
        if s.rng.random() < 1/300: s.pcv0 = float(s.rng.uniform(25, 55))   # operator retunes PCV
        if s.rng.random() < 1/300: s.lcv0 = float(s.rng.uniform(20, 40))   # operator retunes LCV
        # PLC logic: PI level -> FCV, PI pressure -> heater; overrides replace demands
        eL = s.sp["LEVEL_SP"] - s.level; s.iL = np.clip(s.iL + 0.02 * eL, -50, 50)
        eP = s.sp["PRESS_SP"] - s.press; s.iP = np.clip(s.iP + 0.01 * eP, -50, 50)
        dem = {"FCV_D": np.clip(30 + 2.0 * eL + s.iL, 0, 100),
               "LCV_D": s.lcv0, "PCV_D": s.pcv0}
        s.heater = np.clip(50 + 1.5 * eP + s.iP, 0, 100)
        dem.update({k: v for k, v in s.force.items() if k in dem})
        if s.trip: dem = {k: 0. for k in dem}; s.heater = 0.
        for k in dem:                           # valve actuators, rate limit 5 %/s
            s.pos[k] += np.clip(dem[k] - s.pos[k], -5, 5)
        steam = 0.5 * s.pos["PCV_D"] * s.press / 80
        feed = 2.0 * s.pos["FCV_D"]
        s.level = np.clip(s.level + 0.01 * (feed - 0.6 * s.pos["LCV_D"] - steam)
                          + s.rng.normal(0, 0.05), 0, 100)
        s.press = np.clip(s.press + 0.04 * s.heater - 0.025 * s.pos["PCV_D"] * s.press / 80
                          - 0.01 * (s.press - 60) * 0.1 + s.rng.normal(0, 0.05), 0, 150)
        s.temp += 0.02 * (60 + s.press - s.temp)
        alarm = (s.level < LIM["LEVEL"][0]) | (s.level > LIM["LEVEL"][1]) << 1 \
              | (s.press > LIM["PRESS"][1]) << 2 | int(s.trip) << 3
        true = np.array([s.level, s.press, feed, steam, s.temp, s.pos["PCV_D"],
                         s.pos["FCV_D"], s.pos["LCV_D"], s.heater, alarm], float)
        # sensor noise: AR(1) coloured + white + quantisation (not on ALARM)
        s.ar = NZ["ar1_coeff"] * s.ar + s.rng.normal(0, NZ["white_std"], len(RESP))
        meas = true + s.ar; meas[-1] = alarm
        meas[:-1] = np.round(meas[:-1] / NZ["quantisation"]) * NZ["quantisation"]
        return meas, true, dem

def run(b, n, t0=0, hook=None):
    rows = []
    for t in range(n):
        if hook: hook(b, t)
        meas, true, dem = b.step()
        rows.append([t0 + t, *meas, *[dem[k] for k in CMDS],
                     b.sp["LEVEL_SP"], b.sp["PRESS_SP"],
                     int(np.any(true[[0]] < LIM["LEVEL"][0]) or true[0] > LIM["LEVEL"][1]
                         or true[1] > LIM["PRESS"][1])])
    return pd.DataFrame(rows, columns=["t", *RESP, *CMDS, "LEVEL_SP", "PRESS_SP", "unsafe"])

def gen_normal():
    rng = np.random.default_rng(C["seeds"]["generation"])
    regs, ho = C["plant"]["regimes"], C["plant"]["heldout_regime"]
    seen = [r for i, r in enumerate(regs) if i != ho]
    n = int(C["generation"]["normal_hours"] * 3600); blk = 7200   # regime switch every 2 h
    b, dfs = Boiler(rng, seen[0]), []
    for i, t0 in enumerate(range(0, n, blk)):
        b.sp = dict(seen[i % len(seen)]); dfs.append(run(b, blk, t0).assign(regime=i % len(seen)))
    df = pd.concat(dfs, ignore_index=True)
    sp = C["generation"]["split"]; a, v = int(len(df) * sp["train"]), int(len(df) * (sp["train"] + sp["val"]))
    b.sp = dict(regs[ho]); hold = run(b, 4 * 3600, n).assign(regime=ho)   # unseen regime -> test only
    for name, part in [("train", df[:a]), ("val", df[a:v]), ("test", pd.concat([df[v:], hold]))]:
        part.to_csv(OUT / f"normal_{name}.csv.gz", index=False); print(name, len(part), "rows")

ATT = {   # scenario -> hook applying the attack from onset; v scales payload strength
 "S1": lambda b, v: b.sp.update(LEVEL_SP=80 + 2 * v),                       # Setpoint manipulation
 "S2": lambda b, v: b.force.update(FCV_D=80 + 2 * v),                       # Actuator forcing
 "S3": lambda b, v: b.force.update(PCV_D=10 - v, FCV_D=80 + 2 * v, LCV_D=0),# Control takeover
 "S4": lambda b, v: b.sp.update(PRESS_SP=110 + 3 * v),                      # Logic overwrite
 "S5": lambda b, v: setattr(b, "trip", True),                               # Forced restart/shutdown
}

def gen_attacks():
    L, regs, out = C["generation"]["episode_length_s"], C["plant"]["regimes"], []
    for sc, f in ATT.items():
        for v in range(C["generation"]["payload_variants"]):
            for seed in C["seeds"]["training"]:
                rng = np.random.default_rng(hash((sc, v, seed)) % 2**32)
                onset = int(rng.integers(120, 300))
                b = Boiler(rng, regs[int(rng.integers(0, 4))])
                hook = lambda bb, t: f(bb, v) if t == onset else None
                out.append(run(b, L, hook=hook).assign(scenario=sc, variant=v, seed=seed,
                           onset=onset, label=lambda d: (d.t >= onset).astype(int)))
    df = pd.concat(out, ignore_index=True); df.to_csv(OUT / "attacks.csv.gz", index=False)
    print("attack episodes:", df.groupby(["scenario", "variant", "seed"]).ngroups,
          "| unsafe rate by scenario:", df[df.label == 1].groupby("scenario").unsafe.mean().round(3).to_dict())

def gen_benign():
    L, regs, out = C["generation"]["episode_length_s"], C["plant"]["regimes"], []
    for e in range(C["generation"]["benign_episodes"]):
        rng = np.random.default_rng(10_000 + e); r = regs[int(rng.integers(0, 4))]
        b = Boiler(rng, r); tw = int(rng.integers(120, 300)); d = float(rng.uniform(-5, 5))
        hook = lambda bb, t: bb.sp.update(LEVEL_SP=r["LEVEL_SP"] + d) if t == tw else None
        out.append(run(b, L, hook=hook).assign(episode=e, write_t=tw, label=0))
    df = pd.concat(out, ignore_index=True); df.to_csv(OUT / "benign.csv.gz", index=False)
    print("benign episodes:", e + 1, "| unsafe rows:", int(df.unsafe.sum()))

TR = C.get("trace_recording", {}); CTRL = TR.get("control_register", 100)

def serve_plc():
    """Live soft PLC running the Boiler on Modbus/TCP, with failure injection for D3 (Failure-trace library)."""
    import asyncio, os, time, logging
    from pymodbus.server import StartAsyncTcpServer
    from pymodbus.datastore import ModbusSlaveContext, ModbusServerContext, ModbusSequentialDataBlock
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)
    class Ctx(ModbusSlaveContext):
        storm = False
        def getValues(s, fc, a, count=1):
            if s.storm and fc in (3, 4) and a < CTRL: raise RuntimeError("exception storm")
            return super().getValues(fc, a, count)
    st = Ctx(hr=ModbusSequentialDataBlock(0, [0] * 256))
    ctx = ModbusServerContext(slaves=st, single=True)
    b = Boiler(np.random.default_rng(int(os.environ.get("POSSUM_SEED", 0))), C["plant"]["regimes"][int(os.environ.get("POSSUM_REGIME", 0))])
    for _ in range(int(os.environ.get("POSSUM_PREROLL", 900))): b.step()   # offline pre-roll; all regimes settled by 702 s
    async def loop():
        k = 0; _cmd_snap = None; _alarm_snap = 0   # Option 2: last server writebacks (cmd regs + alarm) to detect external writes
        st.setValues(3, 20, [int(b.sp['LEVEL_SP']), int(b.sp['PRESS_SP'])])
        while True:
            m = st.getValues(3, CTRL, 1)[0]
            if m:
                st.setValues(3, CTRL, [0])
                if m == 1: os._exit(1)                      # F1 (Process kill)
                if m == 2: time.sleep(10**6)                # F2 (Hang)
                if m == 3: os._exit(3)                      # F3 (Watchdog restart), recorder relaunches
                if m == 4: st.storm = True                  # F4 (Exception storm)
                if m == 5: time.sleep(TR["link_loss_s"])    # F5 (Link loss)
                if m == 6: b.trip = True                    # F6 (Process trip)
            if k % 10 == 0:
                ls, ps = st.getValues(3, 20, 2); ls, ps = min(ls, 100), min(ps, 150); st.setValues(3, 20, [ls, ps]); b.sp.update(LEVEL_SP=ls, PRESS_SP=ps)
                cmd = st.getValues(3, 10, len(CMDS))                       # Option 2: regs 10-12 as of now
                if _cmd_snap is not None:                                  # anything != the server's last writeback is an external (attacker) write
                    for i, cc in enumerate(CMDS):
                        if cmd[i] == 255: b.trip = True                    # S5 (T0816): sentinel 255 -> clean forced stop (no force pollution)
                        elif cmd[i] != _cmd_snap[i]: b.force[cc] = float(cmd[i])
                meas, _, dem = b.step()
                st.setValues(3, 0, [int(np.clip(round(x), 0, 65535)) for x in meas])
                st.setValues(3, 10, [int(dem[c]) for c in CMDS])
                _cmd_snap = [int(dem[c]) for c in CMDS]                    # snapshot exactly what the server just wrote
                _alarm_snap = int(np.clip(round(meas[9]), 0, 65535))       # snapshot the server's own alarm writeback
                st.setValues(3, 20, [int(b.sp["LEVEL_SP"]), int(b.sp["PRESS_SP"])])
            k += 1; await asyncio.sleep(0.1)
    async def main():
        asyncio.create_task(loop())
        await StartAsyncTcpServer(context=ctx, address=(C["network"]["host"], C["network"]["plc_port"]))
    asyncio.run(main())

def record_traces():
    """Crash the live PLC in modes F1-F6 and record the attacker-side network view."""
    import logging; logging.getLogger("pymodbus").setLevel(logging.CRITICAL)
    import subprocess, time, csv
    from pymodbus.client import ModbusTcpClient
    H, P = C["network"]["host"], C["network"]["plc_port"]
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else None
    out = Path(C["paths"]["traces"]); out.mkdir(exist_ok=True); fcsv = out / "failure_traces.csv"
    fh = open(fcsv, "w", newline=""); w = csv.writer(fh)
    w.writerow(["mode", "pattern", "repeat", "t", "after_trigger", "outcome", "exc_code", "latency_ms", *RESP])
    launch = lambda: subprocess.Popen([sys.executable, __file__, "plc"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def wait_up():
        for _ in range(100):
            c = ModbusTcpClient(H, port=P, timeout=0.5, retries=0)
            if c.connect(): c.close(); return
            time.sleep(0.1)
        raise RuntimeError("PLC did not start; is the PLC port free?")
    def poll(cl):
        t0 = time.perf_counter()
        try:
            r = cl.read_holding_registers(0, len(RESP), slave=1)
            ms = (time.perf_counter() - t0) * 1000
            if r.isError():
                code = getattr(r, "exception_code", None)
                return ("exception" if code is not None else "no_response"), code, ms, [None] * len(RESP)
            return "ok", None, ms, list(r.registers)
        except Exception as e:
            return type(e).__name__, None, (time.perf_counter() - t0) * 1000, [None] * len(RESP)
    modes = [m for m in C["failure_modes"] if m.startswith("F")]
    for mode in modes:
        n = reps or C["failure_modes"][mode]["repeats"]
        for pat in C["failure_modes"]["polling_patterns"]:
            dt = float(pat.split("_")[1].rstrip("s"))
            for r in range(n):
                p = launch(); wait_up()
                cl = ModbusTcpClient(H, port=P, timeout=TR["timeout_s"], retries=0); cl.connect()
                t0, trig, relaunched = time.time(), None, False
                while time.time() - t0 < TR["pre_s"] + TR["post_s"]:
                    tr = time.time() - t0
                    if trig is None and tr >= TR["pre_s"]:
                        try:
                            tc = ModbusTcpClient(H, port=P, timeout=1, retries=0); tc.connect()
                            tc.write_register(CTRL, int(mode[1]), slave=1); tc.close()
                        except Exception: pass
                        trig = tr
                    if mode == "F3" and trig and not relaunched and p.poll() is not None \
                            and tr - trig >= TR["restart_delay_s"]:
                        p = launch(); relaunched = True
                    o, code, ms, vals = poll(cl)
                    w.writerow([mode, pat, r, round(tr, 3), int(trig is not None), o, code, round(ms, 3), *vals])
                    time.sleep(max(0.0, dt - ms / 1000))
                cl.close(); p.kill(); p.wait(); fh.flush(); time.sleep(0.5)
            print(f"{mode} ({C['failure_modes'][mode]['name']}) {pat}: {n} runs done", flush=True)
    fh.close()
    df = pd.read_csv(fcsv); df.to_csv(out / "failure_traces.csv.gz", index=False); fcsv.unlink()
    print("\nAfter-trigger outcome share per mode:")
    print(df[df.after_trigger == 1].groupby("mode").outcome.value_counts(normalize=True).round(2).unstack(fill_value=0))

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd == "plc": serve_plc()
    elif cmd == "traces": record_traces()
    else:
        for name, fn in [("normal", gen_normal), ("attacks", gen_attacks), ("benign", gen_benign)]:
            if cmd in (name, "all"): fn()
