# POSSUM Pre-Registered Protocol v1.0
Frozen before any held-out test data, test episode or test trace is used for evaluation.
Changes after freezing go to docs/DECISIONS.md, dated and justified; post-result changes are marked editorial.

## 1. Data use
- D1 (Soft-PLC plant data): train/val/test time-ordered as generated; test includes held-out regime 4.
- Attack episodes: seeds 0-2 tuning/training, seeds 3-4 test (100 test episodes = 5 scenarios x 10 variants x 2 seeds).
- Benign episodes: 0-24 tuning, 25-49 test.
- D3 (Failure-trace library): repeats 0-19 training, 20-29 test, split by run.
- D2 (HAI dataset): splits and masks identical to prior work.

## 2. Settings chosen by fixed rules (validation data only)
- Sentinel theta_watchful: smallest value with benign false-alarm rate <= 5% per episode.
- Sentinel theta_compliant: smallest value with benign false-alarm rate <= 1% per episode.
- Twin: Consistent Decoy grid and selection rule as in prior work, retrained on D1.
- Detectors: MiniRocket, RNN discriminator, SimProcess (published + corrected settings), timing/response classifier.
- Death time: twin-predicted payload effect time; signature: failure mode matching the scenario effect
  (overflow/overpressure -> F6 (Process trip) then F1 (Process kill); outage -> F3 (Watchdog restart) without recovery).

## 3. Attacker
- Scripted A1 (Network-only attacker) and A2 (Network + HMI attacker) per scenario S1-S5 with a success check:
  target tag beyond effect threshold, or device unresponsive after payload. Disengages when check passes, or after 900 s.
- Detectability attackers trained on labelled windows (worst case: normal references; realistic: attack/failure references).

## 4. Primary hypotheses (one family, Holm, alpha = 0.05, one-sided)
| ID | Pass criterion | Unit, test | m |
|---|---|---|---|
| H1 (Disengagement-with-belief) | POSSUM rate > each of B1 (Detect-and-block), B4 (Physics-aware honeypot redirect), B6 (DRL deception orchestration) | test episode, exact McNemar | 3 |
| H2 (Death-trace indistinguishability) | AUC(POSSUM vs genuine) < AUC(B7 (Naive death persona) vs genuine) and < AUC(B8 (Static fault persona) vs genuine) | trace window, run-level bootstrap | 2 |
| H3 (Reference-dependent detectability) | detectability vs attack reference < vs normal reference | window, 1 h block bootstrap | 1 |
| H4 (Production continuity and safety) | continuity POSSUM > B0 (No defence); safety violations = 0 (reported, not tested) | test episode, Wilcoxon | 1 |
| H5 (False-positive cost) | cost graded machine < AB5 (No WATCHFUL state) | benign test episode, Wilcoxon | 1 |
Total m = 8. Effect sizes: paired differences, 95% bootstrap CIs (10,000), rank-biserial r.

## 5. Metrics
- Disengagement-with-belief: attacker stops because its success check passed.
- Production continuity: fraction of episode time real plant within +/-5% of setpoint, no trip.
- False-positive cost: seconds of benign operator writes blocked or diverted.
- Detectability: |accuracy - 0.5|; AUC for traces.
- Latency: median and p99 per request, gateway vs direct.

## 6. Reporting
All baselines B0-B9, ablations AB1-AB6, negative results and deviations are reported.
