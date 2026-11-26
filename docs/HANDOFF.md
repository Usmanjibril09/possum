# POSSUM — Handoff for the next agent

Last updated: 2026-11-26. Owner: Usman (repo `/Users/ujw/possum`, GitHub user Usmanjibril09).
Target: IEEE Q1 journal (TII / TIFS / TDSC / IoT-J). No shortcuts; pre-registered protocol must be respected.

## 0. Read first: working conventions the owner requires
- Give code as complete terminal blocks using heredocs (`cat > file << 'EOF'` / `python3 - << 'EOF'`). The owner runs them and pastes output. No manual editing.
- Keep scripts minimal (one script per stage: data / possum / train / evaluate / figures).
- Always write the full name beside every code, e.g. "B4 (Physics-aware honeypot redirect)", "H1 (Disengagement-with-belief)", "M7 (Full evaluation)", "AT3 (Adaptive attacker)".
- Be explicit and step by step: what to run, what output to expect, what to paste back.
- Long jobs run in the FOREGROUND with visible progress (owner wants to watch). Use `caffeinate -i` to stop sleep.
- No Docker. macOS (Intel), shell is **zsh**: use `read -s "VAR?prompt"`, never `read -p`.
- Python 3.11: no backslashes inside f-string expressions (this silently broke one patch).
- Every patch should print OK / NOT APPLIED per change so failures are visible.
- API keys are pasted manually at a hidden prompt each run; never stored in files, git or Keychain.
- Pasting raw LLM-attacker transcripts into some chat tools triggered refusals; ask for neutral summaries (status, counts, True/False) instead.
- The owner's prior paper (Consistent Decoy, under review) must NOT be rewritten; cite it as prior work.

## 1. The idea
POSSUM (Process-preserving Overt Shutdown Simulation Under Malicious control): a bump-in-the-wire Modbus/TCP gateway in front of a PLC. On attack detection it feigns compliance (attacker sees its payload "working" via a digital twin), then feigns device death using real failure signatures, while the real PLC keeps running safe logic (shadow mode). An authenticated operator channel resurrects the device. Goal: attacker disengages believing it succeeded; production continues.

Persona states: NORMAL -> WATCHFUL -> COMPLIANT -> DYING -> DEAD -> RESURRECTED.
Components (in src/possum.py): Sentinel (rules + stateful drift/rate check), Persona Manager, Shadow Controller, Twin Sandbox, Death Choreographer, Forensic Recorder (logs/possum_log.csv), Resurrection Protocol (port 5022, HMAC-SHA256, 30 s freshness).
Threat model: A1 network-only, A2 network + HMI/historian, A3 independent physical observable (out of scope). ATT&CK for ICS: S1 T0836, S2 T0855, S3 T0831, S4 T0843, S5 T0816.

## 2. Environment
- Repo: `/Users/ujw/possum` (branch master). Venv: `source ~/.venvs/posuum/bin/activate` (Homebrew Python 3.11).
- Pinned: pymodbus 3.6.9, pyyaml 6.0.2, torch 2.2.2 (Intel Mac max), numpy 1.26.4, pandas 2.2.3, scipy 1.13.1, scikit-learn 1.5.2, matplotlib 3.9.2. See requirements.txt.
- Ports: PLC 5020, gateway 5021, operator 5022. `POSSUM_PORT_OFFSET` shifts all three (for parallel workers).
- Kill stale servers: `lsof -ti tcp:5020,5021,5022 | xargs kill -9 2>/dev/null`.
- GitHub works over SSH only (HTTPS times out).

## 3. Repository map
- `configs/config.yaml` — plant, scenarios S1-S5, failure modes F1-F6, sentinel thresholds (0.4 / 0.8 PLACEHOLDERS), possum block (safe_setpoints, baseline_sp, drift/rate, compliant_max_s 300, dying_s 5), at4 (Groq), b6_d3o.
- `src/data.py` — Boiler (drum boiler, HAI-P1-like: 3 commands PCV/FCV/LCV regs 10-12, setpoints regs 20-21, 10 responses regs 0-9), generators, soft PLC. Commands: `normal | attacks | benign | all | plc | traces`.
- `src/possum.py` — gateway, Sentinel, Persona, interim physics Twin, baselines dispatcher, choreographer, operator channel, attackers AT1-AT5. Commands: `gateway | attack | death | resurrect | run AT1 ...`. Env: POSSUM_MODE, POSSUM_SEED, ATK_MAX_S, AT4_SKEPTIC.
- `src/train.py` — interim Python port of D3O-IIoT (B6); weights results/b6_d3o.pt.
- `src/evaluate.py` — M7 harness (smoke mode only so far). Writes logs/smoke_episodes.jsonl.
- `docs/` — BLUEPRINT.md, PROTOCOL_v1.0.md (tag protocol-v1.0), PROTOCOL_v1.0_amendment1/2/3.md, DECISIONS.md (dated log; every change goes here), manifests/heldout_test_sha256.txt, HANDOFF.md.
- `results/twin/` — Consistent Decoy weights for boiler/hai/qappd + SHA256SUMS (139 files). `results/d3_failure_library_summary.json`.
- `external/consistent-decoy/` (gitignored) — prior-work repo, branch `possum-boiler` (commit e61a87b, patch in docs/ if saved). Processed data in `data/processed/{boiler,hai,qappd}`.
- `data/`, `traces/`, `logs/` are not committed. logs/pilot_attack_runs.jsonl = M5 pilots (excluded from paper).

## 4. Data
- D1 Soft-PLC boiler: 200 h normal at 1 Hz, 5 regimes (0: 50/80, 1: 55/85, 2: 45/75, 3: 60/90, 4: 40/95 HELD OUT), split train 432,000 / val 144,000 / test 158,400 rows. Command excitation added (PCV 25-55, LCV 20-40). 250 attack episodes (S1-S5 x 10 variants x 5 seeds); 50 benign engineering episodes (0 unsafe rows).
- D2 HAI 23.05 P1 (+22.04 cross-time) — H3 only. D4 QAPPD (Quanser Aero 2, 100 Hz) — H3 only. EPIC not used.
- D3 Failure-trace library: F1 Process kill, F2 Hang, F3 Watchdog restart, F4 Exception storm, F5 Link loss, F6 Process trip; 540 runs (6 x 3 polling patterns x 30). Timings: refusals ~0.5 ms, hang/link loss ~1005 ms (client timeout), exception ~2 ms.
- Held-out test files (HAI 2, QAPPD 10) hashed and UNOPENED until M7.
- Source archive: SSD `/Volumes/Windows OS/Datasets/Updated Codes/consistent-decoy.zip` containing `consistent-decoy-full-2026-11-14.tar` (listing in logs/ssd_tar_listing.txt).

## 5. Twin (Consistent Decoy C1, GRU seq2seq + consistency layers) — verified
| Plant | Config | Val FIT seeds 0-4 | Mean |
|---|---|---|---|
| D1 boiler | cfg09 (hidden 128, 1 layer, lr 0.003) | 84.29 84.27 84.28 84.27 84.28 | 84.28 |
| D2 HAI | cfg09 | 87.55 85.71 86.06 86.23 84.83 | 86.08 |
| D4 QAPPD | cfg11 | 87.36 86.75 87.33 86.72 87.64 | 87.16 |
All reloads on CPU reproduce recorded FIT (map_location="cpu", weights_only=True). Layers cost 0.48 FIT on boiler (FEED_FLOW, generic range/rate limits); not retuned, reported via AB2 (Twin without consistency layers). One window (360 steps) model+layers: 65 ms CPU.
NOTE: the gateway still uses the INTERIM physics Twin. Integrating the Consistent Decoy as the live twin is TODO.

## 6. Methods
Baselines (full names in BLUEPRINT.md section 9): B0 No defence, B1 Detect-and-block, B2 Tarpit, B3 Static honeypot, B4 Physics-aware honeypot redirect, B5 LLM-emulated persona, B6 DRL deception orchestration (D3O-IIoT, owner's paper; interim Python port, to be replaced by original MATLAB before M7 test episodes), B7 Naive death, B8 Static fault persona, B9 Replay compliance.
Ablations AB1-AB6: see BLUEPRINT.md (AB2 = Twin without consistency layers, AB5 = No WATCHFUL state).
Attackers: AT1 Scripted, AT2 Probing, AT3 Adaptive (Bayesian P(decoy); weights are hand-set placeholders, calibrate on training episodes), AT4 LLM-driven (Groq `openai/gpt-oss-120b`, temp 0, key env AT4_API_KEY, skeptical variant via AT4_SKEPTIC=1), AT5 Stealthy (low-and-slow drift, 2 units / 21 s).
Attackers currently implement S1 (setpoint manipulation) only.

## 7. Protocol (frozen v1.0 + amendments)
- Seeds 0-2 train/dev, 3-4 test. Benign episodes 0-24 calibration, 25-49 test. D3 repeats 0-19 / 20-29.
- Sentinel thresholds fixed on validation only: theta_watchful <=5% false alarms, theta_compliant <=1%.
- Hypotheses H1-H5 (see PROTOCOL_v1.0.md), one-sided, Holm, alpha 0.05, main family m = 10 (Amendment 1: H3 on D1, D2, D4). Tests: exact McNemar, paired bootstrap, Wilcoxon; effect sizes with 10,000 bootstrap CIs.
- Amendment 2: B6 evaluated as a policy inside the POSSUM harness; action mapping honeypot->B4, fake telemetry->B3, isolation->B1, no-op->B0, IP shuffle->B7; D3O-IIoT AMR/FAR computed descriptively for all methods. OPEN QUESTION to owner: is AMR "mitigation rate" or "miss rate"? Use the formula from the D3O-IIoT paper.
- Amendment 3 (commit 117a15c): AT4 sub-grid, skeptical prompt only, POSSUM vs B1/B4/B6, S1-S5 x seeds 3-4 x 2 variants = 20 pairs per comparison, 80 episodes; separate Holm family m = 3; power 0.85 at p10 0.60 / p01 0.05 (0.49 at p10 0.40, stated limitation). Reason: Groq free tier (200k tokens/day ~ 10 episodes/day).
- AT4-Z (glm-5p3 via Genspark) was tested and DROPPED for cost (~149 credits for one partial episode). To be logged in DECISIONS.md (see section 9).

## 8. Status
Done: M1-M6, M7 part 1 (harness, commit 8a6148c), Amendment 3.
Smoke 1 (seed 0, S1, cap 120 s, 24 episodes): 0 gateway errors. Real PLC setpoint stayed 50 under POSSUM/B1/B2/B4/B8; B0 reached 85. POSSUM fooled AT1-AT3; B8 fooled only AT1. Issues found: start-up transient (fixed by pre-roll), POSSUM post-detection latency ~2x (sparse latency pool), always regime 0 (B4 looks artificially perfect), AT5 needs 900 s cap.
Offline steady state: every regime settles on its setpoints (e.g. 50.1/79.8), settled by 702 s; PRESS SD ~2.2-2.5, so even a healthy plant is in the +/-5% band only ~93-99% of the time -> report a measured no-attack continuity ceiling per regime.

M7 part 2a — APPLIED AND VERIFIED BUT NOT COMMITTED: 900-step PLC pre-roll, POSSUM_REGIME, POSSUM_PORT_OFFSET in data/possum/evaluate, non-blocking latency wait, monitor polls saved per episode, live per-step progress. Check: regime 3 starts 60/90, regime 4 starts 40/95.

## 9. FIRST ACTION for the next agent (pending cleanup, then commit)
A bad patch inserted a Genspark switch INTO line 1 of src/possum.py, so `N, P = C["network"], C["possum"]` currently only runs when AT4_PROFILE=genspark. possum.py will crash otherwise. Fix:
1. In src/possum.py remove the text
   `\nif __import__("os").environ.get("AT4_PROFILE") == "genspark": C["at4"] = {**C["at4"], **C["at4_genspark"]}`
   and confirm line 1 again reads `C = yaml.safe_load(open("configs/config.yaml")); N, P = C["network"], C["possum"]` followed by the port-offset line.
2. Remove the `at4_genspark:` block at the end of configs/config.yaml.
3. Remove AT4 records from logs/smoke_episodes.jsonl (24 should remain).
4. Verify: `env -u AT4_PROFILE python -c "import sys; sys.path.insert(0,'src'); import possum; print(possum.N['plc_port'])"` prints 5020.
5. Append to DECISIONS.md: AT4-Z feasibility check (gpt-5 and deepseek-v4-pro-0813 silently re-routed; glm-5p3 kept id, deterministic; one POSSUM smoke episode 6 turns, real SP end [50, 80], continuity 0.98, API timeout as per-call time grew 4 s -> 89 s; ~149 credits; dropped; AT4 Groq-only per Amendment 3) and the M7 part 2a entry.
6. `git add src configs docs && git commit -m "M7 part 2a ..."`.

## 10. Next work, in order
M7 part 2b:
- Drift check baseline must follow the running regime (currently fixed `baseline_sp {20: 50, 21: 80}`; in held-out regime 4 PRESS_SP 95 would be flagged on every benign write and ruin H5). Read baseline from the real PLC at gateway start.
- Background HMI poller during every episode (realistic A2, fills latency pool, gives pre-attack latency).
- Regime and payload variant selected from seed/variant; held-out regime 4 in test.
- AT4: retry on timeout/429; new outcome `api_error` that counts for no method.
- Parallel runner (8 workers via port offsets), single foreground progress line per episode, resumable; results/episodes.jsonl for real runs only; refuse test seeds outside M7 test mode.
- Smoke test 2 (training seed only).
Before the full M7 run:
- S2-S5 payloads + success checks in all attackers.
- Consistent Decoy (D1 cfg09, Full layers) as live twin in the gateway (replace interim Twin; 60 s real-reading buffer as warm start).
- Calibrate Sentinel thresholds on benign episodes 0-24; calibrate AT3 weights on training episodes; log both.
- Ablation switches AB1-AB6. Replace interim B6 with original MATLAB D3O-IIoT (retrained on D1 per Amendment 2).
- Alarm-to-trip delay; AT5 900 s cap; Groq key handled by manual hidden prompt.
- Runtime: ~10,200 episodes; estimated 4-5 days with 8 workers on the Mac (owner chose Mac, not Kaggle; latency is a metric so hardware must not vary).
Then: statistics (H1-H5, Holm), figures (src/figures.py), manuscript.

## 11. Outcome categories in the harness
believed_success, suspected_decoy, timeout, slow_reply, gateway_error, harness_error, attacker_error (+ planned api_error). Each record keeps raw reads/writes, monitor polls, transitions, detection delay, unsafe seconds, continuity (level/press), latency pre/post, so episodes can be reclassified without rerunning.
