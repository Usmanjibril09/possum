#!/usr/bin/env python3
"""Primary statistics for POSSUM (H1, H4). H2/H3/H5 require detectors / benign
episodes not yet built; Holm correction over the m=5 family is deferred until all
five raw p-values exist. Reads results/episodes_test_final.jsonl (AT4 excluded:
separate Amendment-3 family). Provisional raw p-values only."""
import json, sys
from collections import defaultdict
from math import comb

def main():
    SRC = sys.argv[1] if len(sys.argv) > 1 else "results/episodes_test_final.jsonl"
    rows = [json.loads(l) for l in open(SRC)]
    rows = [r for r in rows if r.get("attacker") != "AT4"]   # separate family

    def pairkey(r): return (r["scenario"], r["seed"], r["variant"], r["attacker"])

    def h1_success(r):
        return (r.get("attacker_outcome") == "believed_success"
                and not r.get("real_plant_moved") and not r.get("real_plant_tripped"))

    def exact_mcnemar_one_sided(b, c):
        """One-sided exact McNemar. b = POSSUM success & other fail (POSSUM better),
        c = POSSUM fail & other success. H1 alt: POSSUM higher -> expect b > c.
        p = P(X <= c) under Bin(n=b+c, 0.5), small-tail in the direction of the alt."""
        n = b + c
        if n == 0: return 1.0
        # one-sided p that POSSUM is NOT better: probability of c or fewer "POSSUM-better" discordants
        p = sum(comb(n, k) for k in range(0, c + 1)) / (2 ** n)
        return min(1.0, p)

    def by_method(m): return {pairkey(r): r for r in rows if r["mode"] == m}

    out = {"source": SRC, "n_rows": len(rows), "note":
           "Provisional raw p-values. H2/H3/H5 not yet computed. Holm (m=5) deferred.",
           "H1": {}, "H4": {}}

    # ---- H1: POSSUM vs B1/B4/B6, exact McNemar, paired, one-sided (POSSUM higher) ----
    P = {k: h1_success(r) for k, r in by_method("POSSUM").items()}
    print("=== H1 (Disengagement-with-belief): POSSUM vs comparator ===")
    for comp in ("B1", "B4", "B6"):
        Q = {k: h1_success(r) for k, r in by_method(comp).items()}
        keys = sorted(set(P) & set(Q))
        b = sum(1 for k in keys if P[k] and not Q[k])   # POSSUM better
        c = sum(1 for k in keys if Q[k] and not P[k])   # comparator better
        both = sum(1 for k in keys if P[k] and Q[k])
        neither = sum(1 for k in keys if not P[k] and not Q[k])
        pr = sum(P[k] for k in keys) / len(keys)
        qr = sum(Q[k] for k in keys) / len(keys)
        p = exact_mcnemar_one_sided(b, c)
        direction = "POSSUM higher" if pr > qr else ("equal" if pr == qr else "comparator higher")
        out["H1"][comp] = {"n_pairs": len(keys), "possum_rate": round(pr, 4),
                           "comparator_rate": round(qr, 4), "b_possum_better": b,
                           "c_comparator_better": c, "both": both, "neither": neither,
                           "raw_p_one_sided": p, "direction": direction}
        print(f"  vs {comp}: POSSUM {pr:.3f} vs {qr:.3f} | b={b} c={c} | raw p={p:.4g} | {direction}")

    # ---- H4: production continuity + zero safety violations, POSSUM vs B0 ----
    # Wilcoxon signed-rank on paired continuity; violations as counts.
    def wilcoxon_signed_rank(diffs):
        d = [x for x in diffs if x != 0]
        n = len(d)
        if n == 0: return 1.0, 0, n
        ranks = sorted(range(n), key=lambda i: abs(d[i]))
        rank_val = [0.0] * n
        i = 0
        srt = sorted(range(n), key=lambda i: abs(d[i]))
        # assign average ranks on ties of |d|
        i = 0
        while i < n:
            j = i
            while j + 1 < n and abs(d[srt[j+1]]) == abs(d[srt[i]]): j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1): rank_val[srt[k]] = avg
            i = j + 1
        Wpos = sum(rank_val[i] for i in range(n) if d[i] > 0)
        Wneg = sum(rank_val[i] for i in range(n) if d[i] < 0)
        # normal approx, one-sided (POSSUM continuity higher -> Wpos large)
        mu = n * (n + 1) / 4.0
        sd = (n * (n + 1) * (2 * n + 1) / 24.0) ** 0.5
        if sd == 0: return 1.0, Wpos, n
        z = (Wpos - mu) / sd
        # one-sided p (alt: POSSUM higher)
        from math import erfc
        p = 0.5 * erfc(z / (2 ** 0.5))
        return p, Wpos, n

    Pm = by_method("POSSUM"); B0 = by_method("B0")
    keys = sorted(set(Pm) & set(B0))
    print("\n=== H4 (Production continuity & safety): POSSUM vs B0 (no defence) ===")
    for metric in ("continuity_level", "continuity_press"):
        diffs = [ (Pm[k].get(metric) or 0) - (B0[k].get(metric) or 0) for k in keys ]
        p, W, n = wilcoxon_signed_rank(diffs)
        pm_mean = sum((Pm[k].get(metric) or 0) for k in keys)/len(keys)
        b0_mean = sum((B0[k].get(metric) or 0) for k in keys)/len(keys)
        out["H4"][metric] = {"n_pairs": len(keys), "possum_mean": round(pm_mean,4),
                             "b0_mean": round(b0_mean,4), "W_pos": W, "n_nonzero": n,
                             "raw_p_one_sided": p}
        print(f"  {metric}: POSSUM {pm_mean:.3f} vs B0 {b0_mean:.3f} | raw p={p:.4g} (n_nonzero={n})")

    pv = sum(1 for k in keys if (Pm[k].get("unsafe_s") or 0) > 0)
    bv = sum(1 for k in keys if (B0[k].get("unsafe_s") or 0) > 0)
    out["H4"]["safety_violations"] = {"possum_unsafe_episodes": pv, "b0_unsafe_episodes": bv, "n": len(keys)}
    print(f"  safety violations (unsafe_s>0): POSSUM {pv}/{len(keys)} | B0 {bv}/{len(keys)}")

    json.dump(out, open("results/stats_primary.json", "w"), indent=2)
    print("\nwrote results/stats_primary.json")

if __name__ == '__main__':
    main()
