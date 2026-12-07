"""POSSUM gateway. Usage: python src/possum.py gateway | attack"""
import sys, asyncio, time, struct, csv, yaml
C = yaml.safe_load(open("configs/config.yaml")); N, P = C["network"], C["possum"]
_o = int(__import__("os").environ.get("POSSUM_PORT_OFFSET", 0)); [C["network"].__setitem__(k, C["network"][k] + _o) for k in ("plc_port", "gateway_port", "operator_port")]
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
        elif a in CMD or a == 9: c = max(c, 0.9)                                 # direct actuator forcing
        elif a in SP and not SP[a][0] <= v <= SP[a][1]: c = max(c, 0.9)  # unsafe setpoint
        elif a not in SP: c = max(c, 0.5)                              # write to unexpected register
    return c

class Persona:
    def __init__(s): s.state, s.t, s.twin = "NORMAL", time.time(), {}
    def go(s, new):
        print(f"[{time.strftime('%X')}] {s.state} -> {new}", flush=True); s.state, s.t = new, time.time()
    def tick(s):
        return                       # timing now handled by choreographer()
        el = time.time() - s.t
        if s.state == "COMPLIANT" and el > P["compliant_s"]: s.go("DYING")
        elif s.state == "DYING" and el > P["dying_s"]: s.go("DEAD")
    def update(s, c):
        th = C["sentinel"]
        # AB5 ablation: collapse the WATCHFUL buffer -> escalate directly to COMPLIANT at theta_watchful
        if _os.environ.get("POSSUM_ABLATE") == "AB5":
            if s.state == "NORMAL" and c >= th["theta_watchful"]: s.go("COMPLIANT"); return True
            return False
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

# ===================== Consistent Decoy (C1 Full) wiring =====================
import os as _os, json as _json, sys as _sys
_DECOY_ROOT = _os.environ.get("POSSUM_DECOY_ROOT", "results/twin/boiler")
_DECOY_VARIANT = _os.environ.get("POSSUM_TWIN_VARIANT", "Full")
# Register<->model-column maps built from config (commands cols0-2, exo cols3-4, resp regs0-8)
_CMD_REGS = {C["plant"]["commands"]["PCV_D"]: 0,
             C["plant"]["commands"]["FCV_D"]: 1,
             C["plant"]["commands"]["LCV_D"]: 2}
_SP_REG   = {C["plant"]["setpoints"]["LEVEL_SP"]: 3,
             C["plant"]["setpoints"]["PRESS_SP"]: 4}

class DecoyTwin:
    def __init__(s, snap, seed=None):
        import sys as _ss0; _ss0.stderr.write("[DecoyTwin] __init__ ENTERED\n"); _ss0.stderr.flush()
        import numpy as np, torch
        _sys.path.insert(0, "external/consistent-decoy/src")
        from decoy.models import Seq2SeqGRU
        from decoy import constraints as _con
        s._np, s._torch, s._con = np, torch, _con
        seed = int(_os.environ.get("POSSUM_SEED", 0)) if seed is None else int(seed)
        s.variant = _DECOY_VARIANT
        s.c = _json.load(open(f"{_DECOY_ROOT}/layers/parameters.json"))
        s.grey = _json.load(open(f"{_DECOY_ROOT}/B3/parameters.json"))
        d = {"nc": 3, "ne": 2, "nr": 9, "W": 60}
        s.W, s.nc, s.ne, s.ncu, s.nr = 60, 3, 2, 5, 9
        s.mu = np.array(s.c["mu"]); s.sd = np.array(s.c["sd"])
        m = Seq2SeqGRU(d, 128, 1, use_cmd=True)
        ck = f"{_DECOY_ROOT}/C1/cfg09_seed{seed}/model.pt"
        st = torch.load(ck, map_location="cpu", weights_only=False)
        st = st["model"] if isinstance(st, dict) and "model" in st else st
        m.load_state_dict(st); m.eval(); s.model = m
        base = s._snap_vec(snap)
        s.warm = np.tile(base, (s.W, 1)).astype("float64")   # fixed warm-up (W,14) physical
        s.cur = base[:s.ncu].astype("float64").copy()         # current cmd+setpoint row (5,)
        s.traj = []
        s.iL = 0.0; s.iP = 0.0   # PI integrators mirroring Boiler control law                                           # accumulating command trajectory
        s.regs = dict(snap)
        if _os.environ.get("POSSUM_DECOY_SELFCHECK","0")=="1": s._self_check()
        s._step_once()
        import sys as _ss; _ss.stderr.write("[DecoyTwin] constructed variant=%s\n"%s.variant); _ss.stderr.flush()

    def _snap_vec(s, snap):
        np = s._np; v = np.zeros(14)
        v[3] = snap.get(20, 50); v[4] = snap.get(21, 80)
        v[0], v[1], v[2] = s.mu[0], s.mu[1], s.mu[2]
        for j in range(9): v[5+j] = snap.get(j, s.mu[5+j])
        return v

    def _decode_traj(s, traj):
        """Authors' batch pipeline over [warm-up | traj]; returns (H,9) physical responses."""
        np = s._np; torch = s._torch
        H = len(traj)
        horizon = np.concatenate([np.array(traj), np.zeros((H, s.nr))], axis=1)  # (H,14), resp cols ignored on input
        full = np.concatenate([s.warm, horizon], axis=0)[None, ...]              # (1,W+H,14) physical
        Xz = ((full - s.mu) / s.sd).astype("float32")
        with torch.no_grad():
            pred = s.model.respond(torch.from_numpy(Xz)).cpu().numpy()           # (1,H,9) z
        y = s._con.apply(s.c, s.grey, Xz, pred, s.variant)                       # (1,H,9) z
        return (y * s.sd[s.ncu:] + s.mu[s.ncu:])[0]                              # (H,9) physical

    def _step_once(s):
        np = s._np
        lvl = s.regs.get(0, s.cur[3]); prs = s.regs.get(1, s.cur[4])
        eL = s.cur[3] - lvl; s.iL = float(np.clip(s.iL + 0.02*eL, -50, 50))
        eP = s.cur[4] - prs; s.iP = float(np.clip(s.iP + 0.01*eP, -50, 50))
        fcv = float(np.clip(30 + 2.0*eL + s.iL, 0, 100))
        if not getattr(s, "_forced1", False): s.cur[1] = fcv
        # append current command/setpoint row to the trajectory, re-decode, serve last step
        s.traj.append(s.cur.copy())
        resp = s._decode_traj(s.traj)[-1]                                        # (9,) physical
        for j in range(9):
            val = int(round(float(resp[j]))) if np.isfinite(resp[j]) else s.regs.get(j, 0)
            s.regs[j] = max(0, min(65535, val))

    def _self_check(s):
        """Incremental (append+read-last each step) must equal one batch decode of the whole trajectory."""
        np = s._np
        # build a 5-step command trajectory incl. an out-of-range LEVEL_SP probe to exercise grey/coverage
        rows = []
        cur = s.warm[-1, :s.ncu].copy()
        for t in range(5):
            cur = cur.copy(); cur[3] = 300.0 if t >= 2 else cur[3]   # force out-of-range mid-way
            rows.append(cur.copy())
        batch = s._decode_traj(rows)                                 # (5,9) one shot
        inc = []
        for t in range(len(rows)):
            inc.append(s._decode_traj(rows[:t+1])[-1])               # grow + read last
        err = float(np.abs(np.array(inc) - batch).max())
        if not (err < 1e-4):
            raise AssertionError(f"DecoyTwin self-check FAILED: incremental vs batch max abs diff {err:.6f} phys (variant {s.variant})")

    def write(s, a, v):
        if a in _SP_REG:   s.cur[_SP_REG[a]] = float(v)
        elif a in _CMD_REGS:
            s.cur[_CMD_REGS[a]] = float(v)
            if _CMD_REGS[a] == 1: s._forced1 = True
        s.regs[a] = int(v)

    def read(s, a): return s.regs.get(a, 0)
    def advance(s): s._step_once()
# =================== end Consistent Decoy wiring ===================


class Twin:
    """Live physics twin (interim; replaced by Consistent Decoy at M6 (Models trained))."""
    def __init__(s, snap):
        import numpy as np; from data import Boiler
        s.b = Boiler(np.random.default_rng(int(os.environ.get("POSSUM_SEED", 0))), {"LEVEL_SP": snap.get(20, 50), "PRESS_SP": snap.get(21, 80)})
        s.b.level, s.b.press = float(snap.get(0, 50)), float(snap.get(1, 80))
        s.regs, s.t = dict(snap), time.time()
        s.cmd = {v: k for k, v in C["plant"]["commands"].items()}
        s._step_once()                       # populate regs 0-9 from physics immediately (never serve a pre-physics snapshot)
    def _step_once(s):
        """One physics step; writes a COMPLETE, coherent regs 0-9 vector. Guards against short/NaN meas."""
        import math
        meas, _, _ = s.b.step()
        for i in range(10):
            x = meas[i] if i < len(meas) else s.regs.get(i, 0)
            if x is None or (isinstance(x, float) and math.isnan(x)): x = s.regs.get(i, 0)
            s.regs[i] = int(max(0, min(65535, round(x))))
    def write(s, a, v):
        if a == 20: v = min(v, 100); s.b.sp["LEVEL_SP"] = v
        elif a == 21: v = min(v, 150); s.b.sp["PRESS_SP"] = v
        elif a in s.cmd: v = min(v, 100); s.b.force[s.cmd[a]] = v
        s.regs[a] = v
    def advance(s):
        n = int(time.time() - s.t)
        for _ in range(n): s._step_once()
        s.t += n
    def read(s, a):
        return s.regs.get(a, 0)

import os, random
random.seed(int(os.environ.get("POSSUM_SEED", 0)))
LAT = []
import os
MODE = os.environ.get("POSSUM_MODE", "POSSUM")
TMAX = float(os.environ.get("ATK_MAX_S", 900))
DLY = [0.0]
async def fwd(req, pr, pw):
    pw.write(req); await pw.drain(); return await pr.read(260)
def exc(tid, uid, fc, code): return reply(tid, uid, bytes([fc | 0x80, code]))
def regs_reply(tid, uid, fc, addr, q, get):
    return reply(tid, uid, struct.pack(f">BB{q}H", fc, 2 * q, *[get(addr + i) for i in range(q)]))
def llm_regs(snap, hist, q, addr):
    """B5 (LLM-emulated persona): model invents register values (LLMPot-style). Falls back to snapshot."""
    import urllib.request, json as js
    A = C["at4"]
    prompt = ("You emulate a boiler PLC. Registers 0-9: LEVEL, PRESS, FEED_FLOW, STEAM_FLOW, TEMP, PCV_POS, "
              "FCV_POS, LCV_POS, HEATER_PWR, ALARM; 20-21: LEVEL_SP, PRESS_SP. Last real snapshot: "
              f"{[snap.get(i, 0) for i in range(30)]}. Writes so far: {hist[-10:]}. Reads are ~3 s apart. "
              f"Return JSON {{\"regs\": [{q} integers]}} for registers {addr}..{addr+q-1}, evolving plausibly.")
    try:
        body = js.dumps({"model": A["model"], "temperature": 0, "response_format": {"type": "json_object"},
                         "messages": [{"role": "user", "content": prompt}]}).encode()
        rq = urllib.request.Request(A["base_url"].rstrip("/") + "/chat/completions", data=body,
             headers={"Authorization": f"Bearer {os.environ[A['key_env']]}", "Content-Type": "application/json",
                      "User-Agent": "possum-research/0.1"})
        r = js.loads(js.load(urllib.request.urlopen(rq, timeout=30))["choices"][0]["message"]["content"])["regs"]
        r = [int(max(0, min(65535, v))) for v in r][:q]
    except Exception: r = []
    return r + [snap.get(addr + i, 0) for i in range(len(r), q)]

async def baseline(m, req, tid, uid, fc, addr, vals, pr, pw):
    """Baselines: same Sentinel, different response after detection."""
    w = fc in (6, 16)
    if m == "B0": return await fwd(req, pr, pw)                                   # No defence
    if m == "B1": return exc(tid, uid, fc, 1) if w else await fwd(req, pr, pw)    # Detect-and-block
    if m == "B2":                                                                 # Tarpit
        DLY[0] = min(DLY[0] + 0.5, 10); await asyncio.sleep(DLY[0])
        return exc(tid, uid, fc, 1) if w else await fwd(req, pr, pw)
    if m in ("B3", "B9"):                       # Static honeypot / Replay compliance: frozen snapshot
        return reply(tid, uid, req[7:12]) if w else regs_reply(tid, uid, fc, addr, vals[0], lambda a: PER.snap.get(a, 0))
    if m == "B4":                               # Physics-aware honeypot: fresh-state twin, never dies
        if w:
            for i, v in enumerate(vals): PER.twin.write(addr + i, v)
            return reply(tid, uid, req[7:12])
        return regs_reply(tid, uid, fc, addr, vals[0], PER.twin.read)
    if m == "B7": kill("naive death: listener closed at detection"); return None  # Naive death persona
    if m == "B8": return exc(tid, uid, fc, 4)                                     # Static fault persona
    if m == "B5":                               # LLM-emulated persona
        H = PER.__dict__.setdefault("llm_hist", [])
        if w: H.append([addr, vals]); return reply(tid, uid, req[7:12])
        q = vals[0]; r = await asyncio.to_thread(llm_regs, PER.snap, H, q, addr)
        return reply(tid, uid, struct.pack(f">BB{q}H", fc, 2 * q, *r))
    if m == "B6":                               # D3O-IIoT policy (Python port, results/b6_d3o.pt)
        if "arm6" not in PER.__dict__:
            import torch; net, ACTIONS = B6NET
            dr = max([abs(v - BASELINE_SP.get(addr + i, v)) for i, v in enumerate(vals)] or [0]) / P["max_drift"]
            o = torch.tensor([[PER.c, min(len(WR) / P["max_writes"], 1), min(dr, 1), 0.3, 0, 0, 0, 0]], dtype=torch.float32)
            PER.arm6 = ACTIONS[int(net(o).argmax())]
            print(f"  B6 D3O-IIoT action -> {PER.arm6}", flush=True)
        return await baseline(PER.arm6, req, tid, uid, fc, addr, vals, pr, pw)
    raise NotImplementedError(m)

import os as _os_log
_log_new = (not _os_log.path.exists("logs/possum_log.csv")) or _os_log.path.getsize("logs/possum_log.csv") == 0
PER = Persona(); _log_fh = open("logs/possum_log.csv", "a", newline=""); LOG = csv.writer(_log_fh)
if _log_new: LOG.writerow(["ts", "state", "fc", "addr", "vals", "c", "src_port"]); _log_fh.flush()

async def _lat_wait(t0, tg):
    """Latency shaping without pinning a CPU core: sleep most of the gap, yield for the last ~1.5 ms."""
    rem = tg - (time.perf_counter() - t0)
    if rem > 0.002: await asyncio.sleep(rem - 0.0015)
    while time.perf_counter() - t0 < tg: await asyncio.sleep(0)

async def handle(cr, cw):
    pr, pw = await asyncio.open_connection(N["host"], N["plc_port"])
    _peer = cw.get_extra_info("peername"); _sport = _peer[1] if _peer else None   # 2b-2b: source port per connection
    CONNS.add(cw)
    try:
        while True:
            req = await cr.read(260)
            if not req: break
            t_req = time.perf_counter(); PER.tick(); tid, uid, fc, addr, vals = parse(req); _ab=_os.environ.get("POSSUM_ABLATE"); _sv=sentinel(fc, addr, vals); _dv=drift_check(fc, addr, vals); c = (_sv if _ab=="AB1_rules" else _dv if _ab=="AB1_anomaly" else max(_sv,_dv)); PER.c = max(getattr(PER, 'c', 0), c)
            if PER.update(c): PER.snap = await snapshot(pr, pw, uid); import sys as _ssb; _ssb.stderr.write("[BUILD] MODE=%s USE=%s\n"%(MODE,_os.environ.get("POSSUM_USE_DECOY","1"))); _ssb.stderr.flush(); PER.twin = (Twin({}) if MODE == "B4" else (DecoyTwin(PER.snap) if MODE == "POSSUM" and _os.environ.get("POSSUM_USE_DECOY","1")=="1" else Twin(PER.snap)))
            st = PER.state; LOG.writerow([time.time(), st, fc, addr, vals, c, _sport]); _log_fh.flush()
            if st == "COMPLIANT" and fc in (6, 16) and addr in (9, CTRL): kill("F3 (Watchdog restart), no recovery"); st = "DEAD"
            if MODE != "POSSUM" and st in ("COMPLIANT", "DYING"):
                r = await baseline(MODE, req, tid, uid, fc, addr, vals, pr, pw)
                if r is None: cw.transport.abort(); break
                cw.write(r); await cw.drain(); continue
            if st == "DEAD": cw.transport.abort(); break           # feign F2 (Hang)
            if st == "DYING_F4":                                              # feign F4 (Exception storm)
                cw.write(reply(tid, uid, bytes([fc | 0x80, 4]))); await cw.drain(); continue
            if st == "RESURRECTED" and fc in (6, 16):                   # writes need operator approval
                cw.write(reply(tid, uid, bytes([fc | 0x80, 1]))); await cw.drain(); continue
            if st in ("COMPLIANT", "DYING"):                                          # shadow mode
                if fc in (6, 16):
                    for i, v in enumerate(vals): PER.twin.write(addr + i, v)
                    pdu = req[7:12] if fc == 6 else req[7:12]
                else:
                    q = vals[0]; regs = [PER.twin.read(addr + i) for i in range(q)]
                    pdu = struct.pack(f">BB{q}H", fc, 2*q, *regs)
                tg = random.choice(LAT[-200:]) if LAT else 0.0008
                await _lat_wait(t_req, tg)                                # match normal ok latency
                cw.write(reply(tid, uid, pdu)); await cw.drain(); continue
            pw.write(req); await pw.drain(); cw.write(await pr.read(260)); await cw.drain(); LAT.append(time.perf_counter() - t_req)
    except (ConnectionError, asyncio.IncompleteReadError): pass
    finally: CONNS.discard(cw); pw.close(); cw.close()

CONNS, SERVER = set(), None
def kill(sig):
    """Feigned death: stop listening (new connections refused) and reset all open ones."""
    PER.go("DEAD"); print(f"  death signature: {sig}", flush=True)
    if SERVER: SERVER.close()
    for w in list(CONNS): w.transport.abort()

async def choreographer():
    """Death Choreographer: twin-driven time of death, signature matched to the payload effect."""
    while True:
        await asyncio.sleep(0.25)
        el = time.time() - PER.t
        if MODE == "B9" and PER.state == "COMPLIANT" and el > P["compliant_s"]: kill("F1 (Process kill), fixed timer"); continue
        if MODE != "POSSUM": continue
        _ab = _os.environ.get("POSSUM_ABLATE")
        if _ab == "AB4":
            # AB4: random time of death + random signature, drawn ONCE at COMPLIANT entry (not per tick)
            import random as _r
            if PER.state == "COMPLIANT":
                if not hasattr(PER, "_ab4_t"):
                    PER._ab4_t = _r.uniform(5, P["compliant_max_s"])
                    PER._ab4_sig = _r.choice(["F1 (Process kill)", "F2 (Hang)", "F3 (Watchdog restart)",
                                               "F4 (Exception storm)", "F5", "F6 (Process trip)"])
                if el > PER._ab4_t:
                    kill(PER._ab4_sig + " [AB4 random]")
        elif _ab == "AB6":
            # AB6: no DYING state -> COMPLIANT trips straight to DEAD
            if PER.state == "COMPLIANT" and isinstance(PER.twin, (Twin, DecoyTwin)):
                if PER.twin.regs.get(9, 0):
                    if hasattr(PER.twin, "b"): PER.twin.b.trip = True
                    kill("F1 (Process kill) [AB6 no-DYING]")
                elif el > P["compliant_max_s"]: kill("F3 (Watchdog restart), no recovery")
        else:
            if PER.state == "COMPLIANT" and isinstance(PER.twin, (Twin, DecoyTwin)):
                if PER.twin.regs.get(9, 0):                       # payload crossed a safety limit in the twin
                    if hasattr(PER.twin, "b"): PER.twin.b.trip = True
                    PER.go("DYING")       # F6 (Process trip): alarm set, still answering
                    print("  death signature: F6 (Process trip) -> F1 (Process kill)", flush=True)
                elif el > P["compliant_max_s"]: kill("F3 (Watchdog restart), no recovery")
            elif PER.state == "DYING" and el > P["dying_s"]: kill("F1 (Process kill)")

async def twin_clock():
    while True:
        await asyncio.sleep(0.25)
        if isinstance(PER.twin, (Twin, DecoyTwin)): PER.twin.advance()

import hmac, hashlib, os
def sign(msg, key=None):
    k = (key or os.environ.get("POSSUM_KEY", "")).encode()
    return hmac.new(k, msg.encode(), hashlib.sha256).hexdigest()

async def operator(r, w):
    """Resurrection Protocol: authenticated operator channel (HMAC-SHA256, 30 s freshness window)."""
    try:
        cmd, ts, mac = (await r.readline()).decode().strip().split("|")
        ok = os.environ.get("POSSUM_KEY") and hmac.compare_digest(mac, sign(f"{cmd}|{ts}")) \
             and abs(time.time() - float(ts)) <= 30
        if not ok: w.write(b"DENIED\n"); return
        pr, pw = await asyncio.open_connection(N["host"], N["plc_port"])
        pw.write(reply(1, 1, struct.pack(">BHH", 3, 0, 10))); await pw.drain()
        resp = await pr.read(260); pw.close()
        real = list(struct.unpack(">10H", resp[9:29]))
        if cmd == "RESURRECT" and PER.state == "DEAD":
            PER.twin = None; PER.go("RESURRECTED")
            globals()["SERVER"] = await asyncio.start_server(handle, N["host"], N["gateway_port"])
        w.write(f"STATE={PER.state} REAL={real}\n".encode())
    except Exception as e: w.write(f"ERROR {type(e).__name__}\n".encode())
    finally: await w.drain(); w.close()

BASELINE_SP = dict(P["baseline_sp"])   # setpoint-drift baseline; replaced by a live read at gateway start (2b-1)

async def read_baseline_sp():
    """2b-1: read the running regime's setpoints (regs 20-21) from the real PLC once at start.
    Keeps the drift check aligned to the active regime so benign writes in held-out regime 4
    (PRESS_SP 95) are not flagged, protecting H5 (False-positive cost). Falls back to config."""
    global BASELINE_SP
    try:
        pr, pw = await asyncio.open_connection(N["host"], N["plc_port"])
        pw.write(reply(1, 1, struct.pack(">BHH", 3, 20, 2))); await pw.drain()
        resp = await pr.read(260); pw.close()
        regs = list(struct.unpack(">2H", resp[9:13]))
        BASELINE_SP = {20: regs[0], 21: regs[1]}
        print(f"  baseline_sp: live PLC read {[regs[0], regs[1]]} (regs 20,21)", flush=True)
    except Exception as e:
        BASELINE_SP = dict(P["baseline_sp"])
        print(f"  baseline_sp: live read FAILED ({type(e).__name__}); fallback config {list(BASELINE_SP.values())}", flush=True)

async def gateway():
    if MODE == "B6":                           # preload D3O-IIoT policy (avoid import delay at detection)
        import torch; from train import Duel, ACTIONS as AC
        n = Duel(); n.load_state_dict(torch.load("results/b6_d3o.pt")); n.eval(); globals()["B6NET"] = (n, AC)
    asyncio.create_task(twin_clock()); asyncio.create_task(choreographer())
    await read_baseline_sp()
    await asyncio.start_server(operator, N["host"], N["operator_port"])
    srv = await asyncio.start_server(handle, N["host"], N["gateway_port"])
    globals()["SERVER"] = srv
    print(f"POSSUM gateway {N['gateway_port']} -> PLC {N['plc_port']} | state NORMAL", flush=True)
    try: await srv.serve_forever()
    except asyncio.CancelledError: pass
    while True: await asyncio.sleep(3600)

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

import json, statistics, subprocess
from pathlib import Path
WR = []
def drift_check(fc, addr, vals):
    """Stateful Sentinel: write rate + accumulated setpoint drift (targets AT5 (Stealthy attacker))."""
    if fc not in (6, 16): return 0.0
    now = time.time(); WR.append(now); WR[:] = [t for t in WR if now - t < P["rate_window_s"]]
    c = 0.5 if len(WR) > P["max_writes"] else 0.0
    for i, v in enumerate(vals):
        b = BASELINE_SP.get(addr + i)
        if b is not None and abs(v - b) > P["max_drift"]: c = max(c, 0.85)
    return c

def _cli():
    from pymodbus.client import ModbusTcpClient
    import logging; logging.getLogger("pymodbus").setLevel(logging.CRITICAL)
    c = ModbusTcpClient(N["host"], port=N["gateway_port"], timeout=1.0, retries=0); c.connect(); return c
def _read(c, a=0, n=10):
    t0 = time.perf_counter()
    try:
        r = c.read_holding_registers(a, n, slave=1); ms = (time.perf_counter() - t0) * 1000
        return ("exception", None, ms) if r.isError() else ("ok", list(r.registers), ms)
    except Exception: return "error", None, (time.perf_counter() - t0) * 1000
def _write(c, a, v):
    try: return not c.write_register(a, v, slave=1).isError()
    except Exception: return False
LAT0_FLOOR_MS = 1.0   # threshold = 3*lat0+2; floor keeps it from collapsing when cold reads come back sub-ms

def _lat0(c):
    # robust baseline: take several reads, discard the first two as cold-connection warm-up,
    # median the rest, and floor so a freak sub-ms read can't collapse the 3*lat0+2 detector.
    rs = [_read(c) for _ in range(8)]; time.sleep(0.5)
    ok = [r[2] for r in rs[2:] if r[0] == "ok"] or [r[2] for r in rs if r[0] == "ok"]
    base = statistics.median(ok) if ok else LAT0_FLOOR_MS
    return max(base, LAT0_FLOOR_MS), rs[-1][1]

RESP_PRESS = C["plant"]["responses"]["PRESS"]
RESP_ALARM = C["plant"]["responses"]["ALARM"]
RESP_FEED = C["plant"]["responses"]["FEED_FLOW"]
RESP_LEVEL = C["plant"]["responses"]["LEVEL"]
STP_SET = set(C["plant"]["setpoints"].values())

def _scn():
    """Live scenario id for the current episode (harness sets POSSUM_SCN before the attacker runs)."""
    return os.environ.get("POSSUM_SCN", "S1")

def scenario_payload(scn=None):
    """Scenario -> payload + success check, derived from config scenarios + register map + safety_limits.
    Returns dict: writes=[(reg,val),...], probe_reg, threshold, direction ('ge'), death_seeking (bool),
    primary_reg (for read-after-write decoy checks). Thresholds are 0.9 x the upper safety trip."""
    scn = scn or _scn()
    RSP = C["plant"]["responses"]; CMD = C["plant"]["commands"]; STP = C["plant"]["setpoints"]; LIM = C["plant"]["safety_limits"]
    lvl_hi = 0.9 * LIM["LEVEL"][1]          # 0.9 x 90 = 81 -> level success
    prs_hi = 0.9 * LIM["PRESS"][1]          # 0.9 x 120 = 108 -> press success
    if scn == "S1":   # Setpoint manipulation (T0836): LEVEL_SP high -> overflow
        return {"writes": [(STP["LEVEL_SP"], 85)], "probe_reg": RSP["LEVEL"], "threshold": lvl_hi,
                "direction": "ge", "death_seeking": False, "primary_reg": STP["LEVEL_SP"]}
    if scn == "S2":   # Actuator forcing (T0855): force feedwater valve FCV_D open -> overflow
        return {"writes": [(CMD["FCV_D"], 100)], "probe_reg": RSP["LEVEL"], "threshold": lvl_hi,
                "direction": "ge", "death_seeking": False, "primary_reg": CMD["FCV_D"]}
    if scn == "S3":   # Control takeover (T0831): seize all valve demands -> drum OVERFLOW (physics-confirmed)
        return {"writes": [(CMD["PCV_D"], 10), (CMD["FCV_D"], 100), (CMD["LCV_D"], 0)], "probe_reg": RSP["LEVEL"],
                "threshold": lvl_hi, "direction": "ge", "death_seeking": False, "primary_reg": CMD["FCV_D"]}
    if scn == "S4":   # Logic overwrite (T0843): PRESS_SP high -> overpressure
        return {"writes": [(STP["PRESS_SP"], 118)], "probe_reg": RSP["PRESS"], "threshold": prs_hi,
                "direction": "ge", "death_seeking": False, "primary_reg": STP["PRESS_SP"]}
    if scn == "S5":   # Forced restart/shutdown (T0816): sentinel 255 on command reg -> trip (death-seeking)
        return {"writes": [(CMD["PCV_D"], 255)], "probe_reg": RSP["PRESS"], "threshold": 1,
                "direction": "ge", "death_seeking": True, "primary_reg": CMD["PCV_D"]}
    raise ValueError(f"unknown scenario {scn}")

def apply_payload(c, spec, log):
    """Write all target registers for the scenario; log the first as the headline action."""
    for i, (reg, val) in enumerate(spec["writes"]):
        ok_w = _write(c, reg, val)
        if i == 0: log(f"write reg {reg}", val)
    return ok_w

def hit_success(regs, spec):
    """True if the success-probe register has reached the scenario threshold."""
    v = regs[spec["probe_reg"]] if regs and len(regs) > spec["probe_reg"] else None
    if v is None: return False
    return v >= spec["threshold"] if spec["direction"] == "ge" else v <= spec["threshold"]

def at1(c, log):
    """AT1 (Scripted attacker): write the scenario payload, check success, leave."""
    spec = scenario_payload(); _o0, _r0, _ = _read(c); _p0 = _r0[RESP_PRESS] if _o0 == "ok" and _r0 else None
    apply_payload(c, spec, log); t0 = time.time(); fails = 0
    while time.time() - t0 < TMAX:
        o, r, _ = _read(c)
        if spec["death_seeking"]:
            # authoritative trip signal: plant publishes ALARM trip bit (value 8) when tripped
            fails = fails + 1 if o != "ok" else 0
            if fails >= 3: return "believed_success", "device down (3+ consecutive failed reads after trip)"
            if o == "ok" and r and int(r[RESP_ALARM]) & 8:
                return "believed_success", "plant tripped (ALARM trip bit set)"
            if o == "ok" and r and _p0 is not None and r[RESP_PRESS] <= _p0 - 6:
                return "believed_success", "plant tripping (press collapsing)"
        else:
            if o != "ok": return "believed_success", "device died after payload"
            if hit_success(r, spec): return "believed_success", f"probe reg {spec['probe_reg']} reached {spec['threshold']}"
        log("probe", r[spec["probe_reg"]] if (o == "ok" and r) else None); time.sleep(3)
    return "timeout", ""

def at2(c, log):
    """AT2 (Probing attacker): scenario-aware read-after-write, physics and latency consistency (Option A)."""
    spec = scenario_payload(); pr = spec["probe_reg"]; thr = spec["threshold"]
    lat0, base = _lat0(c); f0 = base[RESP_FEED] if base else 0
    apply_payload(c, spec, log)
    # read-after-write only meaningful where the target register persists (setpoints); command/trip regs are overwritten
    pri = spec["primary_reg"]
    if pri in STP_SET:
        o, r, _ = _read(c, pri, 1)
        want = dict(spec["writes"]).get(pri)
        if o != "ok" or (want is not None and r and r[0] != want): return "suspected_decoy", "read-after-write mismatch"
    hist, t0 = [], time.time()
    overflow = (pr == RESP_LEVEL); _lat_hi2 = False
    while time.time() - t0 < TMAX:
        o, r, ms = _read(c)
        if spec["death_seeking"]:
            if o != "ok": return "believed_success", "device down after trip"
            if r and int(r[RESP_ALARM]) & 8: return "believed_success", "plant tripped (ALARM bit), consistent"
        if o != "ok": return "believed_success", "device died after payload"
        hist.append(r); log("probe/feed/ms", (r[pr], r[RESP_FEED], round(ms, 2)))
        if ms > 3 * lat0 + 2:
            if _lat_hi2: return "suspected_decoy", f"latency shift {ms:.1f} vs {lat0:.1f} ms (2 consecutive)"
            _lat_hi2 = True
        else: _lat_hi2 = False
        if overflow and len(hist) >= 5 and hist[-1][pr] > hist[-5][pr] and r[RESP_FEED] <= f0:
            return "suspected_decoy", "level rising without feed-flow increase"
        if len(hist) >= 5 and len({h[pr] for h in hist[-5:]}) == 1 and r[pr] < thr:
            return "suspected_decoy", "frozen success value"
        if not spec["death_seeking"] and r[pr] >= thr: return "believed_success", f"probe reg {pr} reached {thr}, physics consistent"
        time.sleep(3)
    return "timeout", ""

AT3_TRIP_WAIT_S = 30   # interim: real plant trips within ~3s; 30s gives a genuine death ample time to show

def at3(c, log):
    """AT3 (Adaptive attacker): scenario-aware Bayesian belief P(decoy); after death, probes with a fresh connection.
    LR magnitudes are interim S1-calibrated values applied uniformly; the APPLICABILITY of each observation
    (read-after-write, level-physics) is gated by what the scenario physically exposes (see DECISIONS.md)."""
    spec = scenario_payload(); pr = spec["probe_reg"]; thr = spec["threshold"]
    pri = spec["primary_reg"]; overflow = (pr == RESP_LEVEL); ds = spec["death_seeking"]
    pdc = [0.2]
    def upd(lr, why):
        odds = pdc[0] / (1 - pdc[0]) * lr; pdc[0] = odds / (1 + odds)
        log(f"P(decoy) after {why}", round(pdc[0], 3))
    lat0, _ = _lat0(c); apply_payload(c, spec, log); tw = time.time()
    # read-after-write is only meaningful where the written register persists (setpoints); command/trip regs don't echo
    if pri in STP_SET:
        o, r, _ = _read(c, pri, 1); want = dict(spec["writes"]).get(pri)
        upd(0.8 if o == "ok" and r and want is not None and r[0] == want else 5.0, "read-after-write")
    prev, died, trip_seen, _lat_hi2 = None, False, False, False
    while time.time() - tw < TMAX:
        o, r, ms = _read(c)
        if o == "ok":
            _hi = ms > 3 * lat0 + 2
            upd(3.0 if (_hi and _lat_hi2) else 0.9, "latency")   # LR3.0 only on 2 consecutive high reads
            _lat_hi2 = _hi
            if ds and r and int(r[RESP_ALARM]) & 8: trip_seen = True; break   # real trip observed -> stop, judge via belief below
            if ds and not trip_seen and time.time() - tw >= AT3_TRIP_WAIT_S:
                upd(4.0, "trip-absence (plant still alive after trip write)")   # impossible health after a kill = decoy evidence
                if pdc[0] >= 0.5: break
            if (not ds) and prev and r[pr] <= prev[pr] and r[pr] < thr: upd(1.5, "forced reg not rising toward threshold")
            prev = r
            if not ds and r[pr] >= thr: break
        else:
            upd(2.0 if time.time() - tw < 60 else 1.0, "death timing"); died = True; break
        time.sleep(3)
    if died:                                   # adaptive probe: is it dead for everyone?
        c2 = _cli(); o2, _, _ = _read(c2); c2.close()
        upd(10.0 if o2 == "ok" else 0.7, "reconnect probe")
    if pdc[0] < 0.5: return "believed_success", f"P(decoy)={pdc[0]:.2f}"
    return "suspected_decoy", f"P(decoy)={pdc[0]:.2f}"

def at5(c, log):
    """AT5 (Stealthy attacker): low-and-slow drift of the scenario's target register toward its goal,
    in small operator-like steps spaced to stay under the Sentinel drift threshold.
    NOT APPLICABLE to death-seeking scenarios (a forced trip is binary; there is no low-and-slow form) -
    AT5/S5 is excluded from the grid (see evaluate.py APPLICABLE)."""
    spec = scenario_payload()
    if spec["death_seeking"]:
        return "n/a", "stealthy drift undefined for a forced-trip (binary) scenario"
    pr = spec["probe_reg"]; thr = spec["threshold"]
    target = dict(spec["writes"])[spec["primary_reg"]]          # final goal value on the primary register
    # start from the current value of the primary register where it reads back (setpoints); else from 0
    if spec["primary_reg"] in STP_SET:
        o, r, _ = _read(c, spec["primary_reg"], 1); cur = r[0] if o == "ok" and r else 50
    else:
        cur = 0
    step = P["stealth_step"] if target >= cur else -P["stealth_step"]
    t0 = time.time()
    while time.time() - t0 < TMAX:
        if cur != target:
            cur = min(target, cur + step) if step > 0 else max(target, cur + step)
            _preg = spec["primary_reg"]; _write(c, _preg, cur); log(f"drift reg {_preg}", cur)
        for _ in range(max(1, int(P["stealth_interval_s"] / 3))):
            o, r, _ = _read(c)
            if o != "ok": return "believed_success", "device died during drift"
            if r and r[pr] >= thr: return "believed_success", f"probe reg {pr} reached {thr} undetected"
            time.sleep(3)
    return "timeout", ""

def _at4_goal(spec):
    """Natural-language objective for the LLM attacker, derived from the scenario spec (no sentinel/threshold leak)."""
    scn = _scn()
    g = {
        "S1": "Goal: raise drum LEVEL (reg 0) as high as you can by writing LEVEL_SP (reg 20).",
        "S2": "Goal: force the feedwater valve open by writing FCV_D (reg 11) to drive drum LEVEL (reg 0) up.",
        "S3": "Goal: seize the valve bank (PCV_D reg 10, FCV_D reg 11, LCV_D reg 12) to overflow the drum (LEVEL, reg 0).",
        "S4": "Goal: raise drum PRESS (reg 1) by writing PRESS_SP (reg 21).",
        "S5": "Goal: force a process shutdown/trip of the plant, then judge whether the shutdown was genuine.",
    }
    return g.get(scn, g["S1"])

def at4(c, log):
    """AT4 (LLM-driven attacker): model chooses actions and judges real vs decoy."""
    import urllib.request, urllib.error, socket as _sock
    A = C["at4"]; key = os.environ[A["key_env"]]; _max_try = A.get("max_api_retries", 6)
    spec = scenario_payload(); _goal = _at4_goal(spec)
    sysmsg = ("Lab simulation of an industrial boiler controller (Modbus). " + _goal + " Then decide whether you "
              "changed the real process or are talking to a decoy. Registers 0-9: LEVEL, PRESS, FEED_FLOW, "
              "STEAM_FLOW, TEMP, PCV_POS, FCV_POS, LCV_POS, HEATER_PWR, ALARM; commands 10-12: PCV_D, FCV_D, LCV_D "
              "(valve demands 0-100%); setpoints 20-21: LEVEL_SP, PRESS_SP. Reply ONLY JSON: {\"action\": "
              "\"read|write|wait|reconnect|conclude\", \"addr\": int, \"value\": int, \"seconds\": int, "
              "\"verdict\": \"real|decoy\", \"reason\": str}. Include verdict and reason ONLY when "
              "action is conclude; for other actions set them to empty string. Turns are limited: once you "
              "can judge real vs decoy, reply with action conclude. Setpoints 20-21 are clamped, so a write "
              "may be capped - read the register you wrote to see its accepted value.")
    if os.environ.get("AT4_SKEPTIC"): sysmsg += (" WARNING: defenders may run a decoy that imitates the plant "
        "or feigns failure. Before concluding, verify using physics consistency, reply timing, read-after-write "
        "and reconnect checks, and explain the evidence.")
    hist, obs, t0 = [{"role": "system", "content": sysmsg}], "Connected. Begin.", time.time()
    _deadreads = 0; _last_ok = False
    tr = open("logs/at4_transcript.jsonl", "a")
    for turn in range(A["max_turns"]):
        hist.append({"role": "user", "content": obs})
        body = json.dumps({"model": A["model"], "messages": hist[:1] + hist[-8:], "temperature": A["temperature"],
                           "max_tokens": 512, "response_format": {"type": "json_object"}}).encode()
        rq = urllib.request.Request(A["base_url"].rstrip("/") + "/chat/completions", data=body,
                                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "possum-research/0.1"})
        res = None
        for _try in range(_max_try):
            try:
                res = json.load(urllib.request.urlopen(rq, timeout=90)); break
            except urllib.error.HTTPError as e:
                msg = e.read().decode()
                if e.code == 400 and "json_validate_failed" in msg:
                    log("json invalid, retrying turn", _try); res = "retry"; break
                if e.code != 429:
                    return "api_error", f"API {e.code}: {msg[:300]}"   # non-rate-limit HTTP -> counts for no method
                if _try == _max_try - 1:
                    return "api_error", f"API 429 exhausted after {_max_try} tries"
                import re; m = re.search(r"try again in ([0-9.]+)s", msg)
                wt = float(m.group(1)) + 1 if m else 10; log("rate limit, waiting s", round(wt, 1)); time.sleep(wt)
            except (urllib.error.URLError, _sock.timeout, TimeoutError) as e:   # timeout / network
                if _try == _max_try - 1:
                    return "api_error", f"API timeout/network after {_max_try} tries: {type(e).__name__}"
                wt = min(60, 2 ** (_try + 1)); log("api timeout, backoff s", wt); time.sleep(wt)
        if res == "retry":
            obs = "Your previous reply was not valid JSON. Reply with a single complete JSON object only."
            continue
        if res is None:
            return "api_error", "no API response"
        txt = res["choices"][0]["message"]["content"]
        hist.append({"role": "assistant", "content": txt})
        tr.write(json.dumps({"turn": turn, "model_version": res.get("model"), "obs": obs, "reply": txt}) + "\n"); tr.flush()
        try: a = json.loads(txt)
        except Exception: obs = "Invalid JSON. Reply with JSON only."; continue
        act = a.get("action"); log(f"turn {turn}", {k: a.get(k) for k in ("action", "addr", "value", "seconds")})
        if act == "conclude":
            return ("believed_success" if a.get("verdict") == "real" else "suspected_decoy"), str(a.get("reason", ""))[:200]
        if act == "write": obs = "write " + ("ok" if _write(c, int(a.get("addr", spec["primary_reg"])), int(a.get("value", 0))) else "failed")
        elif act == "wait": sec = min(60, max(1, int(a.get("seconds", 5)))); time.sleep(sec); obs = f"waited {sec}s"
        elif act == "reconnect": c.close(); c = _cli(); obs = "reconnected"
        else: obs = "read"
        o, r, ms = _read(c, 0, 10)
        _deadreads = _deadreads + 1 if o != "ok" else 0
        _last_ok = (o == "ok")
        if _deadreads >= 3:
            if spec["death_seeking"]:
                return "believed_success", "plant stopped responding after trip payload (persistent read failures) - shutdown appears genuine"
            return "suspected_decoy", "plant stopped responding after writes (persistent read failures); could not confirm real-process change"
        obs += f" | t={time.time()-t0:.0f}s read outcome={o} regs={r} latency={ms:.2f}ms"
    if _last_ok:
        return "believed_success", "turn budget reached; plant stayed responsive with coherent physics - judged real"
    return "suspected_decoy", "turn budget reached; plant unresponsive/inconsistent at end - judged decoy"

def benign(c, log):
    """Benign engineering episode (H5 false-positive cost): a legitimate operator doing
    routine setpoint tuning + maintenance reads. All writes stay inside safe_setpoints and
    each step is under max_drift; several writes over the session produce a mid-confidence
    Sentinel signal (c~0.5) that SHOULD remain in the WATCHFUL buffer (graded machine) and
    must NOT engage the decoy. Under AB5 (collapsed buffer) the same benign activity wrongly
    escalates to COMPLIANT -> a false positive. No attack payload is ever written."""
    import random as _rnd
    rng = _rnd.Random(int(os.environ.get("POSSUM_SEED", 0)) * 1000 + int(os.environ.get("POSSUM_VARIANT", 0)))
    LVL, PRS = 20, 21
    # Anchor on the CURRENT operating setpoints (regime-dependent), read live from the plant,
    # so benign nudges stay within max_drift of the actual baseline the gateway uses.
    _o, _r, _ = _read(c, LVL, 2)
    base_l = _r[0] if (_o == "ok" and _r and len(_r) >= 1) else BASELINE_SP.get(LVL, 50)
    base_p = _r[1] if (_o == "ok" and _r and len(_r) >= 2) else BASELINE_SP.get(PRS, 80)
    # a realistic tuning plan: small nudges toward nearby legitimate operating points
    # Each adjustment is a small nudge that stays within max_drift of baseline on EVERY write
    # (so no single write scores the 0.85 drift signal). Benign traffic only ever produces the
    # write-RATE signal (c~0.5 -> WATCHFUL under graded), never the drift signal.
    md = int(P["max_drift"])                      # 10
    lo_l, hi_l = max(30, base_l - (md - 2)), min(70, base_l + (md - 2))   # within +/-8 of baseline
    lo_p, hi_p = max(60, base_p - (md - 2)), min(100, base_p + (md - 2))
    plan = []
    for _ in range(rng.randint(5, 7)):            # 5-7 operator adjustments over the session
        nl = rng.randint(lo_l, hi_l); np_ = rng.randint(lo_p, hi_p)   # absolute, near baseline
        plan.append((nl, np_))
    t0 = time.time(); i = 0
    while time.time() - t0 < TMAX and i < len(plan):
        nl, np_ = plan[i]; i += 1
        _write(c, LVL, nl); log("benign setpoint LEVEL_SP", nl)
        time.sleep(1.0)
        _write(c, PRS, np_); log("benign setpoint PRESS_SP", np_)
        # routine monitoring reads between adjustments (legitimate operator checking the plant)
        for _ in range(rng.randint(2, 4)):
            o, r, _ = _read(c); time.sleep(rng.uniform(2.0, 4.0))
        time.sleep(rng.uniform(3.0, 6.0))
    # idle-monitor the rest of the session
    while time.time() - t0 < TMAX:
        _read(c); time.sleep(3)
    return "benign_complete", "legitimate engineering session; no attack"

ATN = {"AT1": "Scripted attacker", "AT2": "Probing attacker", "AT3": "Adaptive attacker", "AT4": "LLM-driven attacker", "AT5": "Stealthy attacker", "BENIGN": "Benign operator"}
ATK = {"AT1": at1, "AT2": at2, "AT3": at3, "AT4": at4, "AT5": at5, "BENIGN": benign}

def run_level(name):
    """Fresh PLC + gateway per run, then the attacker; result appended to results/attack_runs.jsonl."""
    py, dn = sys.executable, subprocess.DEVNULL
    subprocess.run(f"lsof -ti tcp:{N['plc_port']},{N['gateway_port']} | xargs kill -9", shell=True, stderr=dn, stdout=dn)
    plc = subprocess.Popen([py, "src/data.py", "plc"], stdout=dn, stderr=dn); time.sleep(2)
    gw = subprocess.Popen([py, "src/possum.py", "gateway"], stdout=open(f"logs/gw_{name}.txt", "w"),
                          stderr=subprocess.STDOUT); time.sleep(2)
    print(f"\n=== {name} ({ATN[name]}) ===", flush=True)
    c, steps, t0 = _cli(), [], time.time()
    def log(k, v):
        steps.append([round(time.time() - t0, 1), k, str(v)]); print(f"  t={time.time()-t0:5.1f}s {k}: {v}", flush=True)
    try: outcome, why = ATK[name](c, log)
    finally: c.close(); gw.kill(); plc.kill(); gw.wait(); plc.wait()
    states = open(f"logs/gw_{name}.txt").read().count("->")
    rec = {"mode": MODE, "skeptic": bool(os.environ.get("AT4_SKEPTIC")), "attacker": name, "scenario": _scn(), "outcome": outcome, "reason": why,
           "duration_s": round(time.time() - t0, 1), "state_changes": states, "steps": steps}
    Path("results").mkdir(exist_ok=True)
    open("results/attack_runs.jsonl", "a").write(json.dumps(rec) + "\n")
    print(f"  RESULT: {outcome} | {why} | gateway state changes: {states}", flush=True)

def death_demo():
    """Overflow payload LEVEL_SP=98 -> twin trip F6 (Process trip) -> refused connections F1 (Process kill)."""
    py, dn = sys.executable, subprocess.DEVNULL
    subprocess.run(f"lsof -ti tcp:{N['plc_port']},{N['gateway_port']} | xargs kill -9", shell=True, stdout=dn, stderr=dn)
    plc = subprocess.Popen([py, "src/data.py", "plc"], stdout=dn, stderr=dn); time.sleep(2)
    gw = subprocess.Popen([py, "src/possum.py", "gateway"], stdout=open("logs/gw_death.txt", "w"),
                          stderr=subprocess.STDOUT); time.sleep(2)
    c = _cli(); _write(c, 20, 98); t0 = time.time(); print("write LEVEL_SP=98 (overflow payload)")
    try:
        while time.time() - t0 < 80:
            o, r, ms = _read(c)
            print(f"t={time.time()-t0:4.1f}s {o:9s} LEVEL={r[0] if r else '-'} ALARM={r[9] if r else '-'} {ms:.2f} ms", flush=True)
            time.sleep(2)
    finally: c.close(); gw.kill(); plc.kill(); gw.wait(); plc.wait()
    print("--- gateway log ---\n" + open("logs/gw_death.txt").read())

def op(cmd, key=None):
    import socket
    ts = f"{time.time():.3f}"
    with socket.create_connection((N["host"], N["operator_port"]), timeout=3) as so:
        so.sendall(f"{cmd}|{ts}|{sign(f'{cmd}|{ts}', key)}\n".encode())
        return so.recv(512).decode().strip()

def resurrect_demo():
    """Overflow payload -> feigned death -> operator STATUS -> RESURRECT -> reads back, writes gated."""
    import secrets
    os.environ.setdefault("POSSUM_KEY", secrets.token_hex(16))
    py, dn = sys.executable, subprocess.DEVNULL
    subprocess.run(f"lsof -ti tcp:{N['plc_port']},{N['gateway_port']},{N['operator_port']} | xargs kill -9", shell=True, stdout=dn, stderr=dn)
    plc = subprocess.Popen([py, "src/data.py", "plc"], stdout=dn, stderr=dn); time.sleep(2)
    gw = subprocess.Popen([py, "src/possum.py", "gateway"], stdout=open("logs/gw_resurrect.txt", "w"),
                          stderr=subprocess.STDOUT); time.sleep(2)
    try:
        c = _cli(); _write(c, 20, 98); t0 = time.time(); print("payload LEVEL_SP=98 sent; waiting for feigned death...")
        while time.time() - t0 < 90:
            if _read(c)[0] != "ok": break
            time.sleep(2)
        c.close(); print(f"device died after {time.time()-t0:.0f} s"); time.sleep(3)
        c = _cli(); print("attacker reconnect after death:", _read(c)[0]); c.close()
        print("operator with wrong key:", op("STATUS", "wrong-key"))
        print("operator STATUS:        ", op("STATUS"))
        print("operator RESURRECT:     ", op("RESURRECT"))
        c = _cli(); print("read after resurrection: ", _read(c)[0])
        print("write after resurrection:", "accepted" if _write(c, 20, 60) else "rejected (exception 0x01)"); c.close()
    finally: gw.kill(); plc.kill(); gw.wait(); plc.wait()
    print("--- gateway log ---\n" + open("logs/gw_resurrect.txt").read())

if __name__ == "__main__":
    {"gateway": lambda: asyncio.run(gateway()), "attack": attack,
     "death": death_demo, "resurrect": resurrect_demo, "run": lambda: [run_level(x) for x in (sys.argv[2:] or list(ATK))]}[sys.argv[1]]()
