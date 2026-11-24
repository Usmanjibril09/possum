"""POSSUM data generation: D1 (Soft-PLC plant data).
Usage: python src/data.py normal | attacks | benign | all"""
import sys, yaml, numpy as np, pandas as pd
from pathlib import Path

C = yaml.safe_load(open("configs/config.yaml"))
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
        s.ar = np.zeros(len(RESP))
        s.force = {}                           # attacker overrides: tag -> value

    def step(s):
        # PLC logic: PI level -> FCV, PI pressure -> heater; overrides replace demands
        eL = s.sp["LEVEL_SP"] - s.level; s.iL = np.clip(s.iL + 0.02 * eL, -50, 50)
        eP = s.sp["PRESS_SP"] - s.press; s.iP = np.clip(s.iP + 0.01 * eP, -50, 50)
        dem = {"FCV_D": np.clip(30 + 2.0 * eL + s.iL, 0, 100),
               "LCV_D": 30., "PCV_D": 40.}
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

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in [("normal", gen_normal), ("attacks", gen_attacks), ("benign", gen_benign)]:
        if cmd in (name, "all"): fn()
