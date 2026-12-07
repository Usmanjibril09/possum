#!/usr/bin/env python
"""POSSUM H3 (reference-dependent detectability) across three plants — PROTOCOL v1.0 + Amendment 1.

H3 statistic (base protocol, line 30): detectability vs attack reference < vs normal reference,
i.e. delta = det_attack - det_normal, H3 predicts delta < 0.  det = |acc - 0.5|.

Per Amendment 1:
  D1 (boiler, live Soft-PLC): reuse committed episode windows results/h3_windows.npz.
  D2 (HAI), D4 (QAPPD): Consistent Decoy C1 twin on held-out recordings; weights/splits/masks
                        of the prior work, unchanged. H3 only.

Usage:
  python3 src/h3.py --plant boiler    # GATE: must reproduce committed stats_h3.json
  python3 src/h3.py --plant hai       # writes results/stats_h3_d2.json
  python3 src/h3.py --plant qappd     # writes results/stats_h3_d4.json

The boiler run checks its MiniRocket and GRU point estimates against committed
values. It exits nonzero on a mismatch. Run boiler first.
"""
import argparse, json, os, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EXT  = ROOT / "external/consistent-decoy"

import os as _os
_SMOKE = bool(_os.environ.get('H3_SMOKE'))
N_BOOT = 20 if _SMOKE else 200
N_CAP = 300 if _SMOKE else None
CLF_SEEDS = [0] if _SMOKE else [0, 1, 2, 3, 4]
TARGET_T = 25  # downsample detector windows to match D1 length (Amendment note)
def _ds(X):
    import numpy as _np
    if X.shape[1] <= TARGET_T: return X
    idx = _np.linspace(0, X.shape[1]-1, TARGET_T).round().astype(int)
    return X[:, idx, :]
GATE = {  # committed D1 values to reproduce (DECISIONS 2026-12-03)
    "minirocket": dict(delta=0.315, ci=(0.270, 0.363)),
    "gru":        dict(delta=0.363, ci=(0.306, 0.414)),
}
GATE_TOL_DELTA, GATE_TOL_CI = 0.07, 0.05

def log(*a): print(*a, flush=True)

# ---------------- detectors (shared across all plants) ----------------
def _drop_dead(X):
    # X: (n, T, C) raw. Drop channels with zero variance across the pooled set.
    v = X.reshape(-1, X.shape[2]).std(0)
    keep = v > 1e-9
    return X[:, :, keep], keep

def _standardize(X, ref):
    # per-channel z-score using the NORMAL reference's mean/std (matches D1: 'standardized by normal ref')
    mu = ref.reshape(-1, ref.shape[2]).mean(0)
    sd = ref.reshape(-1, ref.shape[2]).std(0); sd[sd < 1e-9] = 1.0
    return (X - mu) / sd

def feat_stat(X):  # SimProcess-style per-window summary stats
    x = X.reshape(X.shape[0], -1)
    return np.concatenate([x.mean(1, keepdims=True), x.std(1, keepdims=True),
                           x.min(1, keepdims=True), x.max(1, keepdims=True),
                           np.median(x, 1, keepdims=True)], 1)

def feat_minirocket(X):
    from sktime.transformations.panel.rocket import MiniRocketMultivariate
    Xp = np.transpose(X, (0, 2, 1)).astype(np.float32)  # (n, C, T)
    mr = MiniRocketMultivariate(random_state=0)
    F = mr.fit_transform(Xp)
    return F.to_numpy() if hasattr(F, "to_numpy") else np.asarray(F)

def acc_ridge(F, y, seed):
    from sklearn.linear_model import RidgeClassifierCV
    from sklearn.model_selection import StratifiedKFold
    F = np.nan_to_num(F.astype(np.float64))
    accs = []
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=seed).split(F, y):
        clf = RidgeClassifierCV(alphas=np.logspace(-3, 3, 10)).fit(F[tr], y[tr])
        accs.append((clf.predict(F[te]) == y[te]).mean())
    return float(np.mean(accs))

def acc_gru(X, y, seed):
    import torch
    torch.manual_seed(seed); rng = np.random.RandomState(seed)
    Xt = torch.from_numpy(X.astype(np.float32)); yt = torch.from_numpy(y.astype(np.int64))
    idx = rng.permutation(len(y)); Xt, yt = Xt[idx], yt[idx]; sp = int(0.7 * len(y))
    net = torch.nn.GRU(X.shape[2], 96, num_layers=2, batch_first=True, dropout=0.1)
    head = torch.nn.Linear(96, 2)
    opt = torch.optim.Adam(list(net.parameters()) + list(head.parameters()), 2e-3)
    for ep in range(120):
        opt.zero_grad()
        h = net(Xt[:sp])[0][:, -1]
        torch.nn.functional.cross_entropy(head(h), yt[:sp]).backward(); opt.step()
    with torch.no_grad():
        pred = head(net(Xt[sp:])[0][:, -1]).argmax(1)
    return float((pred == yt[sp:]).float().mean())

DETS = {"minirocket": ("feat", feat_minirocket), "gru": ("net", acc_gru),
        "simprocess": ("feat", feat_stat)}

def detectability(real, decoy, det, seeds):
    """real/decoy: (n, T, C) raw windows for ONE reference. Returns (acc, det=|acc-.5|)."""
    real, decoy = _ds(real), _ds(decoy)
    print(f"    [detect] {det}: real={len(real)} decoy={len(decoy)} T={real.shape[1]}", flush=True)
    X = np.concatenate([real, decoy]); y = np.concatenate([np.zeros(len(real)), np.ones(len(decoy))]).astype(int)
    X = _standardize(X, real)              # standardize by the real side of THIS reference
    kind, fn = DETS[det]
    if kind == "net":
        accs = [acc_gru(X, y, s) for s in seeds]
    else:
        F = fn(X)
        accs = [acc_ridge(F, y, s) for s in seeds]
    acc = float(np.mean(accs)); return acc, abs(acc - 0.5)

def _acc_from_feats(F, y, seed):
    from sklearn.linear_model import RidgeClassifierCV
    from sklearn.model_selection import StratifiedKFold
    F = np.nan_to_num(F.astype(np.float64)); accs = []
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=seed).split(F, y):
        clf = RidgeClassifierCV(alphas=np.logspace(-3, 3, 10)).fit(F[tr], y[tr])
        accs.append((clf.predict(F[te]) == y[te]).mean())
    return float(np.mean(accs))

def _prep(real, decoy, det):
    """Downsample, standardize, extract features ONCE. Returns (F, y) for the ridge detectors."""
    real, decoy = _ds(real), _ds(decoy)
    X = np.concatenate([real, decoy]); y = np.concatenate([np.zeros(len(real)), np.ones(len(decoy))]).astype(int)
    X = _standardize(X, real)
    fn = feat_minirocket if det == "minirocket" else feat_stat
    return fn(X), y

def centered_bootstrap_p(draws, observed_delta):
    """Estimate the lower-tail probability with bootstrap draws shifted to zero."""
    centered = np.asarray(draws) - observed_delta
    return float((1 + np.count_nonzero(centered <= observed_delta)) / (len(centered) + 1))


def boot_ci(real_n, decoy_n, real_a, decoy_a, det, rng):
    """Bootstrap delta = det_attack - det_normal on CACHED features (resample feature rows)."""
    Fn, yn = _prep(real_n, decoy_n, det)   # features computed ONCE per reference
    Fa, ya = _prep(real_a, decoy_a, det)
    ds = []
    for i in range(N_BOOT):
        bn = rng.randint(0, len(yn), len(yn)); ba = rng.randint(0, len(ya), len(ya))
        dn = abs(_acc_from_feats(Fn[bn], yn[bn], 0) - 0.5)
        da = abs(_acc_from_feats(Fa[ba], ya[ba], 0) - 0.5)
        ds.append(da - dn)
        if (i+1) % 10 == 0: print(f"    [boot {det}] {i+1}/{N_BOOT}", flush=True)
    lo, mid, hi = np.percentile(ds, [2.5, 50, 97.5])
    return float(lo), float(mid), float(hi), ds

# ---------------- D1 (boiler): reuse committed windows, GATE ----------------
def run_boiler():
    z = np.load(ROOT / "results/h3_windows.npz")
    out = {"_meta": {"plant": "D1", "source": "results/h3_windows.npz", "gate": True}}
    for arm in ("POSSUM", "B9"):
        real_n, real_a = z["B0_normal"], z["B0_attack"]
        dec_n,  dec_a  = z[f"{arm}_normal"], z[f"{arm}_attack"]
        # drop globally-dead channels consistently across all four sets
        pool = np.concatenate([real_n, real_a, dec_n, dec_a])
        _, keep = _drop_dead(pool)
        rn, ra, dn, da = (a[:, :, keep] for a in (real_n, real_a, dec_n, dec_a))
        cell = {}
        for det in ("minirocket", "gru", "simprocess"):
            t0 = time.time()
            _, detn = detectability(rn, dn, det, CLF_SEEDS)
            accn, _ = detectability(rn, dn, det, CLF_SEEDS)  # acc for reporting
            acca, deta = detectability(ra, da, det, CLF_SEEDS)
            delta = deta - detn
            lo, mid, hi, draws = (
                boot_ci(rn, dn, ra, da, det, np.random.RandomState(0))
                if det != "simprocess" else (None, None, None, None)
            )
            cell[det] = dict(acc_normal=round(accn,3), det_normal=round(detn,3),
                             acc_attack=round(acca,3), det_attack=round(deta,3),
                             delta_mean=round(mid,3) if mid is not None else round(delta,3),
                             ci95=[round(lo,3),round(hi,3)] if lo is not None else None,
                             observed_delta=float(delta),
                             bootstrap_draws=draws,
                             p_one_sided_sensitivity=(
                                 centered_bootstrap_p(draws, delta) if draws is not None else None
                             ),
                             h3_supported=bool(hi is not None and hi < 0))
            log(f"[boiler/{arm}] {det}: delta={delta:+.3f} ci=({lo},{hi}) ({time.time()-t0:.0f}s)")
        out[arm] = cell
    # GATE check against committed POSSUM values
    ok = True
    for det, g in GATE.items():
        got = out["POSSUM"][det]["observed_delta"]
        if abs(got - g["delta"]) > GATE_TOL_DELTA:
            log(f"GATE FAIL {det}: delta {got} vs committed {g['delta']} (tol {GATE_TOL_DELTA})"); ok = False
    out["_meta"]["gate"] = ok
    if not ok:
        failed = ROOT / "results/stats_h3_gate_failed.json"
        failed.write_text(json.dumps(out, indent=2))
        log(f"[boiler] saved failed-run diagnostics to {failed}")
        log("GATE FAILED — code does not reproduce D1. Do NOT run D2/D4 until this matches."); sys.exit(1)
    log("GATE PASSED — code reproduces D1 within tolerance. Safe to run hai/qappd.")
    (ROOT / "results/stats_h3_gate.json").write_text(json.dumps(out, indent=2))

def gru_predictions(train_x, train_y, test_x, seed):
    import torch

    torch.manual_seed(seed)
    x = torch.from_numpy(train_x.astype(np.float32))
    y = torch.from_numpy(train_y.astype(np.int64))
    net = torch.nn.GRU(x.shape[2], 96, num_layers=2, batch_first=True, dropout=0.1)
    head = torch.nn.Linear(96, 2)
    opt = torch.optim.Adam([*net.parameters(), *head.parameters()], lr=2e-3)
    for _ in range(10 if _SMOKE else 120):
        opt.zero_grad()
        logits = head(net(x)[0][:, -1])
        torch.nn.functional.cross_entropy(logits, y).backward()
        opt.step()
    net.eval()
    head.eval()
    with torch.no_grad():
        test = torch.from_numpy(test_x.astype(np.float32))
        return head(net(test)[0][:, -1]).argmax(1).numpy()


def grouped_predictions(real, decoy, groups, det):
    from sklearn.linear_model import RidgeClassifierCV
    from sklearn.model_selection import GroupKFold

    if det == "minirocket":
        from sktime.transformations.panel.rocket import MiniRocketMultivariate

    X = _ds(np.concatenate((real, decoy)))
    y = np.repeat([0, 1], [len(real), len(decoy)])
    groups = np.concatenate((groups, groups))
    n_groups = len(np.unique(groups))
    log(f"    [detect] {det}: real={len(real)} decoy={len(decoy)} T={X.shape[1]} groups={n_groups}")
    if n_groups < 2:
        return None
    correct = np.zeros(len(y), dtype=float)
    for fold, (tr, te) in enumerate(GroupKFold(min(5, n_groups)).split(X, y, groups)):
        assert not np.intersect1d(groups[tr], groups[te]).size
        real_training = X[tr][y[tr] == 0]
        xtr, xte = (_standardize(X[idx], real_training) for idx in (tr, te))
        if det == "gru":
            pred = gru_predictions(xtr, y[tr], xte, fold)
        else:
            if det == "minirocket":
                transformer = MiniRocketMultivariate(random_state=fold)
                ftr = transformer.fit_transform(xtr.transpose(0, 2, 1).astype(np.float32))
                fte = transformer.transform(xte.transpose(0, 2, 1).astype(np.float32))
            else:
                ftr, fte = feat_stat(xtr), feat_stat(xte)
            clf = RidgeClassifierCV(alphas=np.logspace(-3, 3, 10)).fit(ftr, y[tr])
            pred = clf.predict(fte)
        correct[te] = pred == y[te]
        log(f"    [fold {det}] {fold+1}/{min(5, n_groups)}")
    unique, idx = np.unique(groups, return_inverse=True)
    return np.column_stack((np.bincount(idx, weights=correct, minlength=len(unique)),
                            np.bincount(idx, minlength=len(unique))))


def contrast(normal, attack):
    def accuracy(counts):
        return counts[:, 0].sum() / counts[:, 1].sum()

    def detect(acc):
        return abs(acc - 0.5)

    acc_n = accuracy(normal) if normal is not None else None
    acc_a = accuracy(attack) if attack is not None else None
    d_n = detect(acc_n) if acc_n is not None else None
    d_a = detect(acc_a) if acc_a is not None else None
    delta = d_a - d_n if d_n is not None and d_a is not None else None
    ci = None
    p_one = None
    if normal is not None and attack is not None and min(len(normal), len(attack)) >= 5:
        rng = np.random.default_rng(0)
        draws = []
        for _ in range(N_BOOT):
            nr = normal[rng.integers(len(normal), size=len(normal))]
            ar = attack[rng.integers(len(attack), size=len(attack))]
            draws.append(detect(accuracy(ar)) - detect(accuracy(nr)))
        ci = [float(x) for x in np.percentile(draws, [2.5, 97.5])]
        p_one = centered_bootstrap_p(draws, delta)
    return dict(acc_normal=acc_n, det_normal=d_n, acc_attack=acc_a,
                det_attack=d_a, delta_mean=delta, ci95=ci,
                p_one_sided_sensitivity=p_one,
                normal_group_counts=normal.astype(int).tolist() if normal is not None else None,
                attack_group_counts=attack.astype(int).tolist() if attack is not None else None,
                h3_supported=ci[1] < 0 if ci is not None else None)


# ---------------- D2/D4 (hai/qappd): twin on held-out ----------------
def run_twin(plant):
    sys.path.insert(0, str(EXT / "src"))
    import torch; from decoy import constraints, data, models
    DEV = torch.device("cpu")
    spec = {"hai":   dict(dk="D2", cfg="cfg09", hp=dict(hidden=128, layers=1, lr=3e-3),
                          twin=ROOT/"results/twin/hai/C1",
                          files=[EXT/"data/processed/hai/hai-test1.npz", EXT/"data/processed/hai/hai-test2.npz"],
                          out=ROOT/"results/stats_h3_d2.json"),
            "qappd": dict(dk="D4", cfg="cfg11", hp=dict(hidden=128, layers=2, lr=3e-3),
                          twin=ROOT/"results/twin/qappd/C1",
                          files=sorted((EXT/"data/processed/qappd").glob("test_*.npz")),
                          out=ROOT/"results/stats_h3_d4.json")}[plant]
    cfg = data.load_cfg(); P = data.load_plant(cfg, plant)
    ncu, L, stride, edge = P.nc + P.ne, P.W + P.H, int(P.info["stride"]), P.W
    log(f"[{plant}] nc={P.nc} ne={P.ne} nr={P.nr} W={P.W} H={P.H} stride={stride}")

    def gather(want_attack):
        windows, groups = [], []
        for file_id, path in enumerate(spec["files"]):
            with np.load(path, allow_pickle=False) as z:
                cols = list(z["columns"].astype(str))
                raw = z["X"][:, [cols.index(c) for c in P.info["columns"]]]
                mask = (z["y"] == 1) if want_attack else z["normal"].astype(bool)
            if edge:
                mask[:edge] = False
                mask[-edge:] = False
            boundaries = np.flatnonzero(np.diff(np.r_[False, mask, False]))
            for start, stop in boundaries.reshape(-1, 2):
                # Keep each annotated attack segment intact. Divide long normal runs
                # into disjoint blocks and reject windows spanning block boundaries.
                block_size = stop - start if want_attack else 10 * L
                for left in range(start, stop, block_size):
                    right = min(left + block_size, stop)
                    first = ((left + stride - 1) // stride) * stride
                    for offset in range(first, right - L + 1, stride):
                        windows.append(raw[offset:offset+L])
                        groups.append(f"{file_id}:{left}")
                        if N_CAP and len(windows) == N_CAP:
                            break
                    if N_CAP and len(windows) == N_CAP:
                        break
                if N_CAP and len(windows) == N_CAP:
                    break
            if N_CAP and len(windows) == N_CAP:
                break
        if not windows:
            return None, np.asarray(groups)
        X = (np.stack(windows) - np.asarray(P.info["mu"])) / np.asarray(P.info["sd"])
        return X.astype(np.float32), np.asarray(groups)

    Xin_n, gn = gather(False)
    Xin_a, ga = gather(True)
    if Xin_n is None:
        raise ValueError(f"{plant}: no usable normal reference windows")
    log(f"[{plant}] normal windows={len(gn)} groups={len(np.unique(gn))}; "
        f"attack windows={len(ga)} groups={len(np.unique(ga))}")

    layer_params = json.loads((spec["twin"].parent / "layers/parameters.json").read_text())
    layer_source = "saved parameters"
    if any("band" not in motor for motor in layer_params["motors"]):
        # Older QAPPD exports predate the motor tolerance band. Use the
        # companion evaluator's training-only fit for that parameter schema.
        layer_params = constraints.fit(P, cfg["train"]["c2"])
        layer_source = "companion training-only fit (older export lacks motor bands)"
        log(f"[{plant}] consistency parameters: {layer_source}")
    grey_params = json.loads((spec["twin"].parent / "B3/parameters.json").read_text())

    def twin_resp(Xin, groups):
        if Xin is None:
            return None
        reals, decoys = Xin[:, P.W:, ncu:], []
        for seed in range(5):
            model = models.build("C1", P, spec["hp"]).to(DEV)
            weights = spec["twin"] / f"{spec['cfg']}_seed{seed}" / "model.pt"
            state = torch.load(weights, map_location="cpu", weights_only=True)
            model.load_state_dict(state.get("model", state))
            pred = models.generate(model, Xin, DEV, seed)[..., ncu:]
            decoys.append(constraints.apply(layer_params, grey_params, Xin, pred, "Full"))
            log(f"[{plant}] twin seed{seed} generated with Full layers")
        return np.concatenate([reals] * len(decoys)), np.concatenate(decoys), np.tile(groups, len(decoys))

    normal, attack = twin_resp(Xin_n, gn), twin_resp(Xin_a, ga)
    out = {"POSSUM": {}, "_meta": dict(
        plant=spec["dk"], twin="Consistent Decoy C1 Full, frozen weights", layers=layer_source,
        window=f"W+H={L}, stride={stride}, detector steps={TARGET_T}",
        smoke=_SMOKE, n_boot=N_BOOT, normal_windows=len(gn), attack_windows=len(ga),
        normal_groups=len(np.unique(gn)), attack_groups=len(np.unique(ga)),
        split="Grouped out-of-fold predictions; complete attack segments and disjoint normal blocks",
        directional_test="Post-result sensitivity; centered bootstrap lower tail with plus-one correction",
        group_count_columns=["correct_predictions", "total_predictions"],
        interval="Bootstrap of held-out prediction counts by group; requires at least five per reference",
        statistical_detector="Summary-statistics ridge proxy; distinct from published SimProcess",
        amendment="PROTOCOL_v1.0_amendment1 m=8->10; D2/D4 H3 only",
    )}
    if len(np.unique(ga)) < 5:
        out["_meta"]["attack_ref_caveat"] = "Fewer than five attack groups; no bootstrap interval. Fewer than two also precludes a held-out contrast."

    for det in ("minirocket", "gru", "summary_ridge"):
        nc = grouped_predictions(*normal, det)
        ac = grouped_predictions(*attack, det) if attack is not None else None
        cell = contrast(nc, ac)
        out["POSSUM"][det] = cell
        log(f"[{plant}] {det}: delta={cell['delta_mean']} ci={cell['ci95']}")

    suffix = "_smoke" if _SMOKE else "_grouped"
    dest = spec["out"].with_stem(spec["out"].stem + suffix)
    dest.write_text(json.dumps(out, indent=2))
    log(f"[{plant}] wrote {dest}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--plant", required=True, choices=["boiler","hai","qappd"])
    p = ap.parse_args().plant
    run_boiler() if p == "boiler" else run_twin(p)
