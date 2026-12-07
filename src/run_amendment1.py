"""Run the two external H3 evaluations in the foreground, then report Holm status."""

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
PLANTS = {"hai": "D2", "qappd": "D4"}
PENDING = ("H2_B7", "H2_B8", "H3_D1", "H3_D2", "H3_D4", "H5")


def read_external(path, dataset):
    data = json.loads(path.read_text())
    meta = data["_meta"]
    if (meta.get("plant") != dataset or meta.get("smoke") is not False
            or meta.get("twin") != "Consistent Decoy C1 Full, frozen weights"):
        raise ValueError(f"{path} is not a full grouped result for {dataset}")
    for detector in ("minirocket", "gru", "summary_ridge"):
        row = data["POSSUM"][detector]
        delta = row["delta_mean"]
        if delta is not None and not math.isclose(
            delta, row["det_attack"] - row["det_normal"], abs_tol=1e-12
        ):
            raise ValueError(f"{path} has an inconsistent {detector} contrast")
    return data


def holm(p_values):
    """Return Holm adjusted p-values in the prespecified family."""
    adjusted = {}
    running = 0.0
    for i, (name, p) in enumerate(sorted(p_values.items(), key=lambda pair: pair[1])):
        running = max(running, min(1.0, (len(p_values) - i) * p))
        adjusted[name] = running
    return adjusted


def exact_signed_rank(differences):
    """One-sided conditional sign-randomization with average ranks for ties."""
    ranked = sorted((abs(value), value > 0) for value in differences if value)
    n = len(ranked)
    counts = [0] * (n * (n + 1) + 1)
    counts[0] = 1
    start = upper = observed = 0
    while start < n:
        stop = start + 1
        while stop < n and ranked[stop][0] == ranked[start][0]:
            stop += 1
        rank_twice = start + stop + 1
        for _, positive in ranked[start:stop]:
            upper += rank_twice
            for total in range(upper, rank_twice - 1, -1):
                counts[total] += counts[total - rank_twice]
            observed += rank_twice * positive
        start = stop
    return {"raw_p_one_sided": sum(counts[observed:]) / (2 ** n),
            "nonzero_pairs": n, "positive_rank_sum": observed / 2}


def h4_continuity(path):
    cases = {"POSSUM": {}, "B0": {}}
    with path.open() as source:
        for line in source:
            row = json.loads(line)
            if row["mode"] not in cases or row["attacker"] == "AT4":
                continue
            key = tuple(row[field] for field in ("attacker", "scenario", "variant", "seed"))
            bucket = cases[row["mode"]]
            if key in bucket:
                raise ValueError(f"Duplicate H4 case: {key}")
            bucket[key] = row
    possum, baseline = cases["POSSUM"], cases["B0"]
    if not possum or possum.keys() != baseline.keys():
        raise ValueError("H4 needs matched POSSUM and B0 records")
    results = {}
    for metric in ("continuity_level", "continuity_press"):
        diffs = [
            round(possum[key][metric] * 1000) - round(baseline[key][metric] * 1000)
            for key in possum
        ]
        results[metric] = {"n_pairs": len(diffs), **exact_signed_rank(diffs)}
    return results


def family(primary, directional, h4_joint):
    raw = {
        f"H1_{method}": primary["H1"][method]["raw_p_one_sided"]
        for method in ("B1", "B4", "B6")
    }
    raw.update(dict.fromkeys(PENDING))
    # Intersection-union test: improvement must be supported for both endpoints.
    h4 = primary["H4"]
    raw["H4"] = max(h4[key]["raw_p_one_sided"] for key in
                    ("continuity_level", "continuity_press")) if h4_joint else None
    for name, p in directional.items():
        if name not in PENDING or isinstance(p, bool) or not isinstance(p, (float, int)) or not 0 <= p <= 1:
            raise ValueError(f"Invalid directional p-value entry: {name}")
        raw[name] = p
    assert len(raw) == 10
    return raw


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force", action="store_true", help="Regenerate both full grouped H3 files.")
    ap.add_argument("--directional-p", type=Path,
                    help="Reviewed JSON p-values for H2_B7/H2_B8/H3_D1/H3_D2/H3_D4/H5.")
    ap.add_argument("--h4-both", action="store_true",
                    help="Use max(level p, pressure p) as an explicitly post-result joint H4 sensitivity analysis.")
    args = ap.parse_args()
    env = dict(os.environ)
    env.pop("H3_SMOKE", None)
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        env.setdefault(name, "2")

    external = {}
    for plant, dataset in PLANTS.items():
        path = RESULTS / f"stats_h3_{dataset.lower()}_grouped.json"
        if args.force or not path.exists():
            print(f"[amendment 1] Running {plant} in the foreground", flush=True)
            subprocess.run([sys.executable, "-u", str(ROOT / "src/h3.py"), "--plant", plant],
                           cwd=ROOT, env=env, check=True)
        else:
            print(f"[amendment 1] Reusing {path.name}", flush=True)
        external[dataset] = read_external(path, dataset)

    primary = json.loads((RESULTS / "stats_primary.json").read_text())
    directional = json.loads(args.directional_p.read_text()) if args.directional_p else {}
    h4 = h4_continuity(RESULTS / "episodes_test_final.jsonl") if args.h4_both else None
    if h4 is not None:
        primary["H4"] = h4
    raw = family(primary, directional, args.h4_both)
    pending = [name for name, p in raw.items() if p is None]
    conservative = holm({name: 1.0 if p is None else p for name, p in raw.items()})
    table = {name: {"raw_p": p, "holm_p": conservative[name] if p is not None and not pending else None,
                    "conservative_holm_p": conservative[name] if p is not None else None}
             for name, p in raw.items()}
    output = {
        "m": 10, "alpha": 0.05, "status": "pending" if pending else "complete",
        "pending": pending,
        "note": "Conservative column assigns p=1 to pending tests for sensitivity only; it is not a final test result.",
        "h4_rule": "both endpoints must improve; maximum component p" if args.h4_both else "pending confirmation",
        "h4_components": h4,
        "h4_provenance": "Post-result sensitivity analysis at recorded 0.001 resolution; assumes sign-exchangeable pairs." if h4 else None,
        "h3_external": {plant: value["_meta"] for plant, value in external.items()},
        "comparisons": table,
    }
    dest = RESULTS / "stats_holm_m10.json"
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(output, indent=2) + "\n")
    tmp.replace(dest)
    print(f"[amendment 1] Wrote {dest}", flush=True)
    if pending:
        print("[amendment 1] Final Holm inputs pending: " + ", ".join(pending), flush=True)


if __name__ == "__main__":
    main()
