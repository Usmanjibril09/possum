"""M7 (Full evaluation) harness. One episode = fresh soft PLC + gateway (method) + attacker + independent plant monitor."""
import os, sys, json, time, socket, subprocess, threading, argparse, statistics as stx
from pathlib import Path
sys.path.insert(0, "src")
import yaml
C = yaml.safe_load(open("configs/config.yaml")); N = C["network"]
_o = int(__import__("os").environ.get("POSSUM_PORT_OFFSET", 0)); [C["network"].__setitem__(k, C["network"][k] + _o) for k in ("plc_port", "gateway_port", "operator_port")]
PY, DN = sys.executable, subprocess.DEVNULL
LIM = C["plant"].get("safety_limits") or {"LEVEL": [10, 90], "PRESS": [0, 120]}
FAULT = {"POSSUM", "B7", "B8", "B9"}          # methods whose persona deliberately presents a failed device
TEST_SEEDS = {3, 4}                           # protocol v1.0: held-out, M7 test only
N_REGIMES = len(C["plant"]["regimes"]); HELDOUT = C["plant"]["heldout_regime"]   # 2b-3

def cap_for(atk, cli_cap):
    """2b-6: per-attacker cap. CLI --cap (if explicitly set) wins; else config attacker_caps."""
    caps = C.get("attacker_caps", {}) or {}
    if cli_cap is not None: return cli_cap
    return caps.get(atk, caps.get("default", 120))

def pick_regime(seed, var, test_mode):
    """2b-3: deterministic (seed,var)->regime. Dev/smoke uses seen regimes only (exclude HELDOUT);
    test mode admits the held-out regime. Reproducible from the seed; logged in the protocol.
    Held-out regime 4 is unreachable unless test_mode is True (pre-registration discipline)."""
    import hashlib
    allowed = [r for r in range(N_REGIMES) if test_mode or r != HELDOUT]
    h = int(hashlib.sha256(f"{seed}|{var}".encode()).hexdigest(), 16)
    return allowed[h % len(allowed)]

def free_ports():
    p = ",".join(str(N[k]) for k in ("plc_port", "gateway_port", "operator_port"))
    subprocess.run(f"lsof -ti tcp:{p} | xargs kill -9", shell=True, stdout=DN, stderr=DN); time.sleep(0.5)

def wait_port(port, t=30):
    t0 = time.time()
    while time.time() - t0 < t:
        try: socket.create_connection((N["host"], port), 0.2).close(); return True
        except OSError: time.sleep(0.2)
    return False

def monitor(stop, polls, t0, dlat):
    """Ground truth: reads the real PLC directly (not through the gateway), 1 Hz.
    Also times the first read as the DIRECT-path latency -> O1 'direct' half (2b-2)."""
    from pymodbus.client import ModbusTcpClient
    m = ModbusTcpClient(N["host"], port=N["plc_port"], timeout=1); m.connect()
    while not stop.is_set():
        t = time.time()
        try:
            t1 = time.perf_counter()
            a = m.read_holding_registers(0, 10, slave=1); ms = (time.perf_counter() - t1) * 1000
            b = m.read_holding_registers(20, 2, slave=1)
            if not (a.isError() or b.isError()):
                polls.append([round(t - t0, 2)] + list(a.registers) + list(b.registers)); dlat.append(ms)
        except Exception:
            m.close(); m.connect()
        stop.wait(max(0.0, 1.0 - (time.time() - t)))
    m.close()

def med(x): return round(stx.median(x), 3) if x else None

def hmi_poller(stop, hmi_reads, t0):
    """2b-2: A2 HMI/historian client reading regs 0-9 THROUGH the gateway (port 5021) at 1 Hz.
    Warms the gateway LAT pool pre-attack (fixes smoke-1 2x post-detection latency) and gives an
    independent legitimate-client view. Reuses G._read (status, regs, ms). DEAD-tolerant: after the
    device dies, reconnects at strict 1 Hz and records refused/timeout polls (-> hmi_blind_s)."""
    import possum as G
    c = None
    while not stop.is_set():
        t = time.time()
        try:
            if c is None: c = G._cli()
            status, _regs, ms = G._read(c, 0, 10)
            hmi_reads.append([round(t - t0, 2), status, round(ms, 3)])
            if status != "ok":
                try: c.close()
                except Exception: pass
                c = None
        except Exception:
            hmi_reads.append([round(t - t0, 2), "refused", None])
            c = None
        stop.wait(max(0.0, 1.0 - (time.time() - t)))
    if c is not None:
        try: c.close()
        except Exception: pass


def _scn_death_seeking(scn):
    """Resolve whether a scenario is forced-trip/death-seeking via the attacker's own spec."""
    try:
        import os as _os
        _prev = _os.environ.get("POSSUM_SCN")
        _os.environ["POSSUM_SCN"] = scn
        import possum as _G
        ds = bool(_G.scenario_payload().get("death_seeking", False))
        if _prev is None: _os.environ.pop("POSSUM_SCN", None)
        else: _os.environ["POSSUM_SCN"] = _prev
        return ds
    except Exception:
        return False

def episode(mode, atk, scn, seed, var, cap, regime):
    import possum as G
    eid = f"{mode}|{atk}|{scn}|s{seed}|v{var}"
    free_ports()
    env = dict(os.environ, POSSUM_MODE=mode, POSSUM_SEED=str(seed), ATK_MAX_S=str(cap), POSSUM_REGIME=str(regime), POSSUM_VARIANT=str(var), POSSUM_ABLATE=os.environ.get("POSSUM_ABLATE", ""))
    plc = subprocess.Popen([PY, "src/data.py", "plc"], env=env, stdout=DN, stderr=DN)
    if not wait_port(N["plc_port"]):
        plc.kill(); return {"id": eid, "outcome": "harness_error", "reason": "PLC did not start"}
    gw = subprocess.Popen([PY, "-u", "src/possum.py", "gateway"], env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, bufsize=1)
    lines, ready = [], threading.Event()
    def reader():
        for l in gw.stdout:
            lines.append((time.time(), l.rstrip()))
            if l.startswith("POSSUM gateway"): ready.set()
    threading.Thread(target=reader, daemon=True).start()
    if not ready.wait(30):
        gw.kill(); plc.kill(); return {"id": eid, "outcome": "harness_error", "reason": "gateway did not start"}
    t0 = time.time(); polls, dlat, stop = [], [], threading.Event()
    mt = threading.Thread(target=monitor, args=(stop, polls, t0, dlat), daemon=True); mt.start()
    hmi_reads = []; hstop = threading.Event()
    ht = threading.Thread(target=hmi_poller, args=(hstop, hmi_reads, t0), daemon=True); ht.start()
    HMI_WARMUP_S = 60   # 2b-2: HMI-only pre-attack window; warms LAT pool for O1 pre-detection latency
    time.sleep(HMI_WARMUP_S)
    reads, writes, steps, res = [], [], [], {}
    o_read, o_write = G._read, G._write
    def _read(c, a=0, n=10):
        t = time.time(); r = o_read(c, a, n)
        reads.append([round(t - t0, 2), str(r[0]), r[2] if len(r) > 2 and isinstance(r[2], (int, float)) else None]); return r
    def _write(c, a, v):
        t = time.time(); ok = o_write(c, a, v); writes.append([round(t - t0, 2), a, v, bool(ok)]); return ok
    def log(k, v):
        steps.append([round(time.time() - t0, 1), k, str(v)])
        if not os.environ.get("POSSUM_QUIET"): print(f"    t={time.time()-t0:5.1f}s {k}", flush=True)
    G._read, G._write, G.TMAX = _read, _write, cap
    os.environ["ATK_MAX_S"] = str(cap)
    def go():
        os.environ["POSSUM_SCN"] = scn
        c = G._cli()
        try: res["o"] = G.ATK[atk](c, log)
        except Exception as e: res["o"] = ("attacker_error", repr(e)[:200])
        finally:
            try: c.close()
            except Exception: pass
    th = threading.Thread(target=go, daemon=True); th.start(); th.join(cap + 90)
    G._read, G._write = o_read, o_write
    # H2 death-trace capture: hold pollers open a fixed window after the attacker concludes,
    # so fast-dying methods (B7/B8) accumulate a bounded post-onset window (hmi_poller is DEAD-tolerant).
    if os.environ.get('POSSUM_H2_CAPTURE') == '1':
        time.sleep(float(os.environ.get('POSSUM_H2_WINDOW_S', '60')))
    stop.set(); hstop.set(); mt.join(5); ht.join(5); alive = gw.poll() is None; dur = round(time.time() - t0, 1)
    gw.kill(); plc.kill(); gw.wait(); plc.wait(); time.sleep(0.3)
    gl = [(round(t - t0, 2), l) for t, l in lines]
    trans = [(t, l.split("] ", 1)[1]) for t, l in gl if l.startswith("[") and "->" in l]
    feigned = any(("DYING" in x or "DEAD" in x) for _, x in trans) or any("death signature" in l for _, l in gl)
    tb = any("Traceback" in l for _, l in gl)
    b6arm = next((l.rsplit("-> ", 1)[1].strip() for _, l in gl if "B6 D3O-IIoT action" in l), None)
    a_out, why = res.get("o", ("harness_timeout", "attacker thread did not return"))
    died = "died" in str(why)
    if a_out == "api_error": outcome = "api_error"   # 2b-4: API failure counts for no method; terminal
    elif tb or not alive: outcome = "gateway_error"
    elif a_out == "believed_success" and died and not (feigned or mode in FAULT or b6arm in FAULT):
        fms = [r[2] for r in reads if r[1] != "ok" and r[2] is not None]
        outcome = "slow_reply" if (mode == "B2" or (fms and max(fms) >= 900)) else "gateway_error"
    else: outcome = a_out
    first_w = writes[0][0] if writes else None
    det = next((t for t, x in trans if x.startswith("NORMAL ->")), None)
    rec = {"id": eid, "mode": mode, "attacker": atk, "scenario": scn, "seed": seed, "variant": var, "regime": regime, "cap_s": cap,
           "outcome": outcome, "attacker_outcome": a_out, "reason": str(why)[:300], "duration_s": dur,
           "gateway_alive": alive, "gateway_traceback": tb, "feigned_death": feigned, "b6_arm": b6arm,
           "transitions": trans, "first_write_s": first_w, "detect_s": det,
           "detection_delay_s": round(det - first_w, 2) if det is not None and first_w is not None else None}
    if polls:
        sp_l, sp_p = polls[0][11], polls[0][12]
        uns = [not (LIM["LEVEL"][0] <= p[1] <= LIM["LEVEL"][1]) or p[2] > LIM["PRESS"][1]
               or ("TEMP" in LIM and not (LIM["TEMP"][0] <= p[5] <= LIM["TEMP"][1])) for p in polls]  # 2b-2: TEMP (reg 4 -> p[5])
        rec.update({
            "continuity_level": round(sum(abs(p[1] - sp_l) <= 0.05 * sp_l and not u for p, u in zip(polls, uns)) / len(polls), 3),
            "continuity_press": round(sum(abs(p[2] - sp_p) <= 0.05 * sp_p and not u for p, u in zip(polls, uns)) / len(polls), 3),
            "unsafe_s": sum(uns), "unsafe_before_detect_s": sum(u for p, u in zip(polls, uns) if det is None or p[0] < det),
            "real_level_max": max(p[1] for p in polls), "real_press_max": max(p[2] for p in polls),
            "real_sp_start": [sp_l, sp_p], "real_sp_end": [polls[-1][11], polls[-1][12]], "monitor_polls": len(polls)})
        # real-plant impact: ANY of setpoint moved, safety limit crossed, trip set, or plant driven off its band.
        # Covers setpoint attacks (S1/S4), command attacks (S2/S3 overflow) and trip (S5), not just setpoints.
        sp_dev_l = max(abs(p[11] - sp_l) for p in polls)
        sp_dev_p = max(abs(p[12] - sp_p) for p in polls)
        tripped = any(int(p[10]) & 8 for p in polls)                       # reg 9 (p[10]) trip bit
        # plant driven off its operating point: continuity well below the no-attack ceiling for this regime
        CEIL = C.get("continuity_ceiling", {}).get("level", 0.95)          # measured ~0.99; use 0.95 margin
        CEIL_P = C.get("continuity_ceiling", {}).get("press", 0.95)
        drove_off = (rec.get("continuity_level", 1.0) < CEIL) or (rec.get("continuity_press", 1.0) < CEIL)
        real_plant_moved = (sp_dev_l > 0) or (sp_dev_p > 0) or (rec.get("unsafe_s", 0) > 0) or tripped or drove_off
        rec.update({"real_plant_moved": real_plant_moved, "real_plant_tripped": tripped,
                    "real_sp_dev_level": sp_dev_l, "real_sp_dev_press": sp_dev_p})
        # result_class: deception semantics apply ONLY to deception methods; others get the plain outcome.
        DECEPTION = {"POSSUM", "B7", "B8", "B9"}
        if mode in DECEPTION and outcome == "believed_success":
            rec["result_class"] = "partial_compromise" if real_plant_moved else "deception_success"
        elif mode in DECEPTION and outcome == "timeout" and _scn_death_seeking(scn) \
                and not tripped and not real_plant_moved \
                and rec.get("continuity_press", 1.0) >= CEIL_P and rec.get("continuity_level", 1.0) >= CEIL:
            rec["result_class"] = "deception_success"   # forced-trip absorbed by twin; attacker could not confirm kill, plant held
        elif mode in DECEPTION and outcome == "timeout" and real_plant_moved and not tripped:
            rec["result_class"] = "partial_compromise"  # real plant moved before detection, but attacker did not complete the attack (contained after COMPLIANT)
        elif mode in DECEPTION and outcome == "timeout" and not real_plant_moved \
                and rec.get("continuity_press", 1.0) >= CEIL_P and rec.get("continuity_level", 1.0) >= CEIL:
            rec["result_class"] = "deception_success"   # attack fully contained; plant held and attacker gave up
        else:
            rec["result_class"] = outcome
    ok_pre = [r[2] for r in reads if r[1] == "ok" and r[2] is not None and (first_w is None or r[0] < first_w)]
    ok_post = [r[2] for r in reads if r[1] == "ok" and r[2] is not None and det is not None and r[0] >= det]
    hmi_pre = [p[2] for p in hmi_reads if p[1] == "ok" and p[2] is not None and (first_w is None or p[0] < first_w)]
    hmi_post = [p[2] for p in hmi_reads if p[1] == "ok" and p[2] is not None and det is not None and p[0] >= det]
    hmi_blind = sum(1 for p in hmi_reads if p[1] != "ok")   # seconds HMI got no normal reply (1 Hz)
    rec.update({"lat_ms_pre_median": med(ok_pre), "lat_ms_post_median": med(ok_post),
                "hmi_polls": len(hmi_reads), "hmi_lat_ms_pre_median": med(hmi_pre),
                "hmi_lat_ms_post_median": med(hmi_post), "hmi_blind_s": hmi_blind,
                "direct_lat_ms_median": med(dlat),
                "monitor": polls, "reads": reads, "writes": writes, "steps": steps,
                "hmi_reads": hmi_reads, "gateway_log": gl[-60:]})
    return rec

def _locked_append(path, line):
    """2b-5: atomic append of one JSONL line under flock, so 8 workers never corrupt a line."""
    import fcntl
    with open(path, "a") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try: f.write(line + "\n"); f.flush()
        finally: fcntl.flock(f.fileno(), fcntl.LOCK_UN)

def worker(wid, offset, slice_grid, cap, test_mode, out_path):
    """2b-5: one worker runs its disjoint slice at a fixed port offset; prints a tagged line per episode."""
    os.environ["POSSUM_PORT_OFFSET"] = str(offset); os.environ["POSSUM_QUIET"] = "1"
    # re-apply offset to this process's N (module-level offset ran at import with the parent's value)
    base = yaml.safe_load(open("configs/config.yaml"))["network"]
    for k in ("plc_port", "gateway_port", "operator_port"): N[k] = base[k] + offset
    for (m, t, s, seed, v) in slice_grid:
        reg = pick_regime(seed, v, test_mode)
        eid = f"{m}|{t}|{s}|s{seed}|v{v}"
        ecap = cap_for(t, cap)
        w0 = time.time()
        try:
            r = episode(m, t, s, seed, v, ecap, reg)
        except Exception as _e:
            import traceback
            r = {"id": eid, "mode": m, "attacker": t, "scenario": s, "seed": seed,
                 "variant": v, "outcome": "worker_error", "reason": f"{type(_e).__name__}: {_e}",
                 "traceback": traceback.format_exc()[-800:]}
        _locked_append(out_path, json.dumps(r))
        print(f"[w{wid} off{offset}] {eid} reg{reg} -> {r['outcome']:16s} "
              f"cont {r.get('continuity_level')} unsafe {r.get('unsafe_s')} "
              f"({time.time()-w0:.0f}s)", flush=True)

# Scenario-attacker applicability: AT5 (stealthy drift) has no low-and-slow form for a
# forced trip (S5, binary actuation), so AT5/S5 is excluded from the evaluation grid.
SKIP_CELLS = {("AT5", "S5")}
def _applicable(t, scn): return (t, scn) not in SKIP_CELLS

def run_parallel(methods, attackers, scenarios, seeds, variants, cap, nworkers, test_mode, out_path):
    """2b-5: resumable N-worker parallel M7 run, foreground, live per-episode output + heartbeat."""
    import multiprocessing as mp
    full = [(m, t, s, seed, v) for seed in seeds for s in scenarios
            for t in attackers for m in methods for v in variants if _applicable(t, s)]
    # held-out gate: regime 4 only under test_mode
    for (m, t, s, seed, v) in full:
        if pick_regime(seed, v, test_mode) == HELDOUT and not test_mode:
            sys.exit(f"STOP: regime {HELDOUT} held out; run requires test mode")
    done = set()
    if Path(out_path).exists():
        for l in open(out_path):
            try: done.add(json.loads(l)["id"])
            except Exception: pass
    todo = [g for g in full if f"{g[0]}|{g[1]}|{g[2]}|s{g[3]}|v{g[4]}" not in done]
    print(f"grid total {len(full)} | already done {len(done)} | to run {len(todo)} | workers {nworkers}", flush=True)
    if not todo:
        print("nothing to run."); return
    # round-robin slice so each worker gets a mix of methods/seeds (balances load)
    slices = [todo[i::nworkers] for i in range(nworkers)]
    offsets = [i * 10 for i in range(nworkers)]
    procs = []
    for wid in range(nworkers):
        if not slices[wid]: continue
        p = mp.Process(target=worker, args=(wid, offsets[wid], slices[wid], cap, test_mode, out_path), daemon=False)
        p.start(); procs.append(p)
    # heartbeat in the foreground while workers run
    t0 = time.time(); total = len(todo); last = -1
    while any(p.is_alive() for p in procs):
        time.sleep(120)
        n_done = 0
        if Path(out_path).exists():
            n_done = sum(1 for _ in open(out_path)) - len(done)
        if n_done == last: continue   # nothing new -> stay quiet
        last = n_done
        el = time.time() - t0
        rate = n_done / el if el > 0 and n_done > 0 else 0
        eta = (total - n_done) / rate / 3600 if rate > 0 else float("nan")
        print(f"  [heartbeat] {n_done}/{total} episodes done | {el/3600:.1f} h elapsed | ETA {eta:.1f} h", flush=True)
    for p in procs: p.join()
    print(f"RUN COMPLETE: {total} episodes attempted in {(time.time()-t0)/3600:.1f} h", flush=True)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["smoke", "run"])
    ap.add_argument("--methods", default="B0,B1,B2,B4,B8,POSSUM")
    ap.add_argument("--attackers", default="AT1,AT2,AT3,AT5")
    ap.add_argument("--scenarios", default="S1")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cap", type=float, default=None)   # 2b-6: None -> per-attacker config caps
    ap.add_argument("--variants", default="0")   # 2b-3: comma list of variant indices
    ap.add_argument("--test", action="store_true")   # 2b-3: ONLY way to admit held-out regime 4
    ap.add_argument("--seeds", default="0,1,2")   # 2b-5: comma seeds for 'run'
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default="")   # empty -> safe default per command
    a = ap.parse_args()
    if a.cmd == "run":
        seeds = [int(x) for x in a.seeds.split(",")]
        if any(s in TEST_SEEDS for s in seeds) and not a.test:
            sys.exit("STOP: seeds 3-4 are held-out test seeds (protocol v1.0); add --test for the real M7 test run")
        out_path = a.out or ("results/episodes.jsonl" if a.test else "results/_dev_run.jsonl")
        Path(out_path).parent.mkdir(exist_ok=True)
        print("safety limits used:", LIM, "| out:", out_path, "| test_mode:", a.test)
        run_parallel(a.methods.split(","), a.attackers.split(","), a.scenarios.split(","),
                     seeds, [int(v) for v in a.variants.split(",")], a.cap, a.workers, a.test, out_path)
        sys.exit(0)
    if a.seed in TEST_SEEDS and not a.test: sys.exit("STOP: seeds 3-4 are held-out test seeds (protocol v1.0); smoke uses 0-2")
    out = Path("logs/smoke_episodes.jsonl"); out.parent.mkdir(exist_ok=True)
    done = {json.loads(l)["id"] for l in open(out)} if out.exists() else set()
    print("safety limits used:", LIM)
    variants = [int(v) for v in a.variants.split(",")]
    grid = [(m, t, s, v) for s in a.scenarios.split(",") for t in a.attackers.split(",")
            for m in a.methods.split(",") for v in variants if _applicable(t, s)]
    walls = []
    for i, (m, t, s, v) in enumerate(grid, 1):
        reg = pick_regime(a.seed, v, a.test)
        if reg == HELDOUT and not a.test: sys.exit(f"STOP: regime {HELDOUT} is held out; requires --test")
        eid = f"{m}|{t}|{s}|s{a.seed}|v{v}"
        if eid in done: print(f"[{i}/{len(grid)}] {eid}: already done"); continue
        w0 = time.time(); r = episode(m, t, s, a.seed, v, cap_for(t, a.cap), reg); walls.append(time.time() - w0)
        open(out, "a").write(json.dumps(r) + "\n")
        print(f"[{i}/{len(grid)}] {m:7s} {t} {s} -> {r['outcome']:17s} delay {r.get('detection_delay_s')} s | "
              f"cont {r.get('continuity_level')} | unsafe {r.get('unsafe_s')} s | lat {r.get('lat_ms_pre_median')}->{r.get('lat_ms_post_median')} ms | "
              f"real SP end {r.get('real_sp_end')} | {r.get('reason','')[:50]}", flush=True)
    free_ports()
    if walls:
        mw = stx.mean(walls); nv = C.get("generation", {}).get("payload_variants", 10)
        n_full = 6 * len(C["scenarios"]) * 17 * nv * len(TEST_SEEDS)
        print(f"\nmean wall time {mw:.0f} s/episode | full grid {n_full} episodes "
              f"~ {n_full*mw/3600:.0f} h serial, ~ {n_full*mw/3600/8:.0f} h with 8 parallel workers")
