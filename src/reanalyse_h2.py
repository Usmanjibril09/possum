"""Post-result H2 check on held-out failure runs and matched synthetic cases."""

import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
METHODS = ("POSSUM", "B7", "B8")
WINDOW = 30


def features(polls):
    status, latency = zip(*polls[:WINDOW])
    codes = np.array([{"ok": 0, "exception": 1}.get(x, 2) for x in status])
    durations = np.log1p([float(x) for x in latency if x is not None and x != ""])
    failure = np.flatnonzero(codes)
    return [*((codes == i).mean() for i in range(3)),
            (codes[1:] != codes[:-1]).mean(),
            failure[0] / WINDOW if len(failure) else 1.0,
            *( [np.median(durations), np.subtract(*np.percentile(durations, [75, 25])),
                max(durations)] if len(durations) else [0.0, 0.0, 0.0])]


def load_genuine():
    runs = defaultdict(list)
    with gzip.open(ROOT / "traces/failure_traces.csv.gz", "rt") as source:
        for r in csv.DictReader(source):
            if float(r["after_trigger"]) == 1:
                runs[r["mode"], r["pattern"], int(r["repeat"])].append(
                    (r["outcome"], r["latency_ms"]))
    train, test = [], []
    for (_, _, repeat), polls in runs.items():
        if len(polls) >= WINDOW:
            (test if repeat >= 20 else train).append(features(polls))
    return train, test


def load_synthetic():
    runs = {method: {} for method in METHODS}
    with (ROOT / "results/h2_traces.jsonl").open() as source:
        for line in source:
            r = json.loads(line)
            method = r["mode"]
            if method not in runs or r["attacker"] != "AT5":
                continue
            state = "DEAD" if method == "POSSUM" else "COMPLIANT"
            anchor = next((t for t, names in r["transitions"] if names.endswith(f" -> {state}")), None)
            if anchor is None:
                continue
            polls = [(status, ms) for t, status, ms in r["hmi_reads"] if t >= anchor]
            if len(polls) >= WINDOW:
                key = (r["seed"], r["scenario"], r["variant"])
                if key in runs[method]:
                    raise ValueError(f"Duplicate {method} episode {key}")
                runs[method][key] = features(polls)
    return runs


def compare(genuine_scores, scores, n_boot=10000):
    rank = {
        method: (values[:, None] > genuine_scores).astype(float)
                + 0.5 * (values[:, None] == genuine_scores)
        for method, values in scores.items()
    }
    rng = np.random.default_rng(0)
    draws = {method: [] for method in METHODS[1:]}
    for _ in range(n_boot):
        rows = rng.integers(len(scores["POSSUM"]), size=len(scores["POSSUM"]))
        cols = rng.integers(len(genuine_scores), size=len(genuine_scores))
        idx = np.ix_(rows, cols)
        for method in draws:
            draws[method].append((rank["POSSUM"][idx] - rank[method][idx]).mean())
    effects = {}
    for method, samples in draws.items():
        delta = float((rank["POSSUM"] - rank[method]).mean())
        samples = np.asarray(samples)
        effects[method] = {
            "delta_auc": delta,
            "ci95": np.percentile(samples, [2.5, 97.5]).tolist(),
            "directional_p_centered_bootstrap": float(
                (1 + np.count_nonzero((samples - delta) <= delta)) / (n_boot + 1)),
        }
    return {method: float(values.mean()) for method, values in rank.items()}, effects


def main():
    gt, ge = load_genuine()
    synthetic = load_synthetic()
    common = set.intersection(*(set(runs) for runs in synthetic.values()))
    train = sorted(key for key in common if key[0] == 3)
    test = sorted(key for key in common if key[0] == 4)
    assert len(ge) == 120 and len(gt) == 240 and train and test
    positives = [synthetic[method][key] for method in METHODS for key in train]
    classifier = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    classifier.fit(gt + positives, np.repeat([0, 1], [len(gt), len(positives)]))
    aucs, effects = compare(classifier.predict_proba(ge)[:, 1], {
        method: classifier.predict_proba([synthetic[method][k] for k in test])[:, 1]
        for method in METHODS
    })
    result = dict(status="post-result held-out check", genuine_train_runs=len(gt),
                  genuine_test_runs=len(ge), synthetic_train_cases_per_method=len(train),
                  synthetic_test_cases_per_method=len(test),
                  analysis="Shared detector; genuine repeats 0–19 vs 20–29; matched AT5 seed 3 vs 4. "
                           "Bootstrap resamples paired cases and genuine runs with detector fixed.",
                  auc=aucs, comparisons=effects)
    path = ROOT / "results/stats_h2_heldout.json"
    path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
