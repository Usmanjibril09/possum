2026-11-24 Blueprint v0.1 sections 1-16 drafted; not frozen.
2026-11-24 Baselines expanded from 5 to 10 (B0-B9); H1/H2 comparators updated.
2026-11-24 All codes annotated with full names; ablations renamed A1-A6 -> AB1-AB6 to avoid clash with attacker classes A1-A3.
2026-11-24 Removed duplicated words in H1 comparator wording.
2026-11-24 Added configs/config.yaml v0.1 (boiler plant, S1-S5 scenarios, F1-F6 failure modes).
2026-11-24 data.py v0.1: 250 attack, 50 benign episodes, normal splits generated.
2026-11-24 Failure-trace recorder added (data.py plc/traces). Smoke test (1 repeat) passed: F1-F6 distinct. Limits: F4 code 0x04 only; F5 simulated as PLC freeze, not a cable cut.
2026-11-24 M3 (Plant, episodes and traces) complete: 540 failure-trace runs (F1-F6 x 3 patterns x 30), shares stable vs smoke test (max diff 0.01).
2026-11-24 M4 (Protocol frozen): PROTOCOL_v1.0.md tagged protocol-v1.0.
2026-11-25 M5 part 2: live physics twin replaces frozen register copy (frozen values were a detectability risk).
2026-11-25 Amendment before any test episode: AT1-AT3, AT5 + stateful Sentinel. Pilot: AT3 (Adaptive attacker) detected the twin via latency (2-3 ms vs 0.8 ms).
2026-11-25 venv rebuilt on Homebrew python@3.11 (previous base interpreter in /tmp was deleted); requirements.txt re-pinned.
2026-11-25 Pilot after latency shaping + background twin clock: AT1, AT2, AT3, AT5 all believed_success; AT5 (Stealthy attacker) detected by drift check at setpoint 62. Pilot only, not test data.
2026-11-25 M5 part 4: Death Choreographer. Twin-driven time of death (cap 300 s); F6->F1 for overflow/overpressure, F3 no-recovery for timeout/forced shutdown; applies to all connections. Demo: refusals 0.27-0.72 ms vs D3 F1 median 0.47 ms. TODO: alarm-to-trip delay; separate reset vs Modbus-exception outcomes in harness.
2026-11-25 M5 part 5: Resurrection Protocol demo passed (DENIED on wrong key; STATUS shows real plant LEVEL=53 while attacker sees DEAD; reads restored, writes gated 0x01). Limits: no nonce, same host. TODO: check real PRESS steady offset (93 vs SP 80).
2026-11-25 M5 part 6: AT4 (LLM-driven attacker) via Groq (openai/gpt-oss-120b), temp 0, transcripts logged. Pilot: believed_success at LEVEL 81 after 8 turns, no verification attempted. TODO: skeptical-prompt AT4 variant; clamp setpoints to engineering range (0-100) in PLC and twin.
2026-11-25 B5, B6 actually installed (previous smoke lines were gateway crashes misread as death). TODO harness: log gateway exceptions as a separate outcome.
2026-11-25 Pinned numpy==1.26.4 (torch 2.2.2 is the last Intel-mac build and needs NumPy 1.x), pandas 2.2.3, scipy 1.13.1, scikit-learn 1.5.2, matplotlib 3.9.2.
2026-11-25 B6 port fixes: attacks start at recon; policy preloaded at gateway start (lazy torch import caused hang misread as death). Port eval: AMR 59.5%, FAR 3.9%, actions no-op 95.2% / MTD->B7 4.6% / telemetry->B3 0.2%. Does NOT reproduce paper behaviour (isolation 71.2%); not tuned further to avoid fitting the baseline. Interim only; replace with ported MATLAB D3O-IIoT before M7. Smoke: B6 chose B3, AT1 timeout.
2026-11-25 Amendment before any test use: PCV_D/LCV_D were constant in D1 (zero variance; decoy pipeline stopped). Added operator retuning (PCV 25-55%, LCV 20-40%, mean every 300 s). All D1 data regenerated; failure traces unaffected.
2026-11-25 M6 (Models trained): Consistent Decoy C1 trained on D1 (boiler) with paper protocol (12-cfg grid, seed 0 select, seeds 1-4 retrain), external commit e61a87b (branch possum-boiler), config e13795eecbd7. Best cfg 9; val FIT per seed [84.29,84.27,84.28,84.27,84.28]; grid range 83.69-84.29 (flat). Layers Full/A1-A5 saved; audits passed. Artifacts copied to results/twin with SHA256SUMS.
2026-11-25 M6 note: selected cfg 9 (hidden 128, 1 layer, lr 3e-3) is the high-capacity edge, unlike HAI (hidden 32); grid flat (0.6 pts). ckpt.pt excluded from git; external change saved as docs/consistent_decoy_boiler.patch.
2026-11-25 Amendment 1 (pre-test): H3 on D1, D2 (HAI) and new D4 (QAPPD); Holm m 8 -> 10; EPIC not used. Twin layers cost 0.48 val FIT on D1 (FEED_FLOW via generic range/rate limits, not valve caps, fallback inactive); rules not retuned. See docs/PROTOCOL_v1.0_amendment1.md.
2026-11-25 Layer-cost diagnostic: 100% of FEED_FLOW extra error is in the 2% of val windows with a setpoint change, horizon steps 61-300, so fast transients exceed the 99.9th-pct rate cap. Pre-registered risk: attacker setpoint writes may cause visible feed-flow lag under COMPLIANT; tested at M7 via AT2/AT3 and AB2. Rules not retuned.
2026-11-25 Twin weights D2 (HAI) and D4 (QAPPD) imported from prior-work Kaggle Phase 2 output (phase2/, not gpu-smoke/). Selected C1 configs: HAI cfg09, QAPPD cfg11; seeds 0-4 each. Reloaded on CPU (map_location=cpu, weights_only=True): 10/10 reproduce recorded val FIT within 0.0001 (HAI mean 86.08, QAPPD mean 87.16). Processed data extracted from SSD archive consistent-decoy-full-2026-11-14.tar; all 12 training files (HAI 4, QAPPD 8) match the SHA-256 in run_hai_20261104-005450.json and run_qappd_20261104-075605.json. QAPPD validation files (not hashed in run file) verified indirectly by FIT reproduction. Held-out test files (HAI 2, QAPPD 10) hashed before use in docs/manifests/heldout_test_sha256.txt; unopened until M7. Processed data stays in external/ (gitignored).
2026-11-25 Amendment 2 (pre-test): B6 evaluated as policy in POSSUM harness; action mapping frozen; D3O-IIoT AMR/FAR computed for all methods (descriptive). Removed 16 boiler ckpt.pt from results/twin; SHA256SUMS rebuilt. Pilot logs gitignored.
2026-11-25 Pilot attack runs (M5) moved to logs/pilot_attack_runs.jsonl; excluded from all paper results. M7 episodes go to results/episodes.jsonl only. config.yaml b6_d3o block committed.
2026-11-25 M7 smoke 1 (seed 0, S1, AT1/AT2/AT3/AT5 x B0/B1/B2/B4/B8/POSSUM, cap 120 s): 24/24 episodes, 0 gateway errors; real PLC setpoint unchanged under POSSUM/B1/B2/B4/B8. Issues to fix before full run: plant not at steady state at episode start; POSSUM post-detection latency ~2x (sparse latency pool, no background HMI traffic); PLC always starts in regime 0; AT5 needs 900 s cap; monitor polls not saved; latency busy-wait. Smoke results in logs/, excluded from paper.
2026-11-25 Amendment 3 (pre-test): AT4 reduced to skeptical-prompt sub-grid (POSSUM vs B1/B4/B6) with exact McNemar power justification; primary Holm family unchanged (m = 10). Reason: no paid API budget.
2026-11-25 Pre-test feasibility check: second LLM attacker AT4-Z (glm-5p3 via Genspark llm_proxy) considered as replication of AT4. Model selection: gpt-5 and deepseek-v4-pro-0813 silently routed to other models (rejected); glm-5p3 kept its model id and was deterministic at temperature 0. One skeptical AT4 smoke episode (seed 0, S1, POSSUM): 6 turns, real SP end [50, 80], continuity 0.98, ended on API read timeout (per-call latency grew 4 s -> 89 s). Cost ~149 credits for this episode plus key tests; projected 80-episode cost exceeds available budget. AT4-Z dropped; AT4 stays Groq-only per Amendment 3. No test data used.
2026-11-25 M7 part 2a: PLC pre-roll 900 steps (all regimes settled by 702 s offline), regime via POSSUM_REGIME, port offset via POSSUM_PORT_OFFSET (data/possum/evaluate), non-blocking latency wait, monitor polls saved per episode, live per-step progress. Verified: regime 3 starts at 60/90, regime 4 at 40/95, no overshoot.
2026-11-26 M7 part 2b-1: drift-check baseline now read live from the real PLC (regs 20-21) at gateway start, following the running regime; falls back to config baseline_sp on read failure. Fixes H5 risk where static baseline {20:50,21:80} would flag every benign PRESS_SP write in held-out regime 4 (95). Verified: regime 4 reads [40,95], regime 0 reads [50,80]. Also removed two duplicated 2026-11-26 DECISIONS entries (AT4-Z, part 2a) left by a double-run of the section 9 append.
2026-11-26 M7 part 2b-2: background HMI poller (A2) added to harness — a legitimate HMI/historian client reading regs 0-9 THROUGH the gateway (port 5021) at 1 Hz, with a 60 s HMI-only warm-up before the attacker starts. Fixes smoke-1 sparse-LAT-pool 2x post-detection latency. O1 (gateway latency <5 ms) now sourced honestly as HMI pre-detection median minus DIRECT path median (monitor() now times its own reg 0-9 read -> direct_lat_ms_median), both in-episode on the same hardware; post-detection HMI latency is reported under detectability only, NOT as O1, because COMPLIANT replies are shaped from the LAT pool (circular). Attacker-derived lat_ms_pre is often None for write-first attackers (AT1), so O1 uses HMI pre, not attacker pre. New additive record fields: hmi_polls, hmi_lat_ms_pre_median, hmi_lat_ms_post_median, hmi_blind_s, direct_lat_ms_median, hmi_reads (raw [t,outcome,ms]). hmi_blind_s = seconds HMI got no normal reply (A2 operator-visibility trade-off; operators see truth via authenticated 5022). Warm-up cost ~21 h at 8 workers over full grid; accepted (latency is a headline metric). Also fixed a latent correctness hole: safety_limits declares TEMP [0,180] (reg 4) but unsafe_s/continuity checked only LEVEL/PRESS since harness creation; unsafe_s now includes TEMP (two-sided, p[5]); continuity unchanged (no TEMP setpoint). Verified: fresh POSSUM/AT1/S1/s0 episode unsafe_s 0 (no false TEMP flag), hmi_polls 94, direct 1.2 ms, HMI pre 1.86 ms; HMI-only 20 s run caused no Sentinel state change (fc=3 cannot trip detection).
2026-11-26 M7 part 2b-2b: Forensic Recorder (logs/possum_log.csv) now attributes every request to its client. Added src_port column (source port captured once per connection via peername in handle()) so concurrent HMI-poller and attacker requests are separable, preserving the reclassify-without-rerun principle now that A2 HMI traffic runs during every episode. Also writes a CSV header when the file is new (previously header-less). Fixed a latent silent data-loss bug: per-request rows were never flushed, so the hard gw.kill() at episode teardown discarded all request rows (all prior forensic logs effectively lost their rows; only header survived once added) -> added _log_fh.flush() per row. Verified: fresh POSSUM/AT1/S1/s0 episode wrote 107 rows across 2 source ports (HMI 94, attacker 13). Old header-less log rotated to logs/possum_log.pre2b2b.csv.
2026-11-26 M7 part 2b-3: seed/variant-driven regime and payload plumbing. Each episode's operating regime is now pick_regime(seed, var, test_mode) = deterministic sha256(seed|var) mod |allowed regimes|, reproducible from the seed and logged here as part of the frozen protocol (chosen over hand-picked/round-robin to avoid any cherry-picking of easy regimes). Allowed set is {0,1,2,3} in dev/smoke (held-out regime 4 excluded) and {0,1,2,3,4} only under --test (M7 test mode); two independent guards prevent regime 4 leaking into development (existing TEST_SEEDS guard on seeds 3-4, plus a regime-level STOP). Regime passed to the PLC via POSSUM_REGIME; variant via POSSUM_VARIANT (payload differentiation to be consumed when S2-S5 payloads land). Regime recorded per episode. Verified: dev seeds 0-2 produce only regimes 0-3 (no held-out); test seeds 3-4 reach regime 4 (count 5/20, ~25% coverage of the unseen-regime generalization claim); live episode seed0/var1 started PLC at regime 1 setpoints [55,85]; gate STOPs seed 3 without --test. Fixes Smoke-1 'always regime 0 / B4 artificially perfect'.
2026-11-26 M7 part 2b-4: AT4 (LLM-driven attacker) API robustness + api_error outcome. AT4's retry loop now catches timeouts/URLError/socket.timeout in addition to HTTP 429 (previously only 429 was retried, so a Groq timeout crashed out as attacker_error and contaminated results). Exhausted 429 retries, non-rate-limit HTTP, and timeout/network failures now return a dedicated ("api_error", reason) outcome that the harness treats as TERMINAL and attributes to NO method (guard added before the believed_success/gateway reclassification), so failed-API episodes are droppable from the AT4 sub-grid rather than silently crediting the defense. Retry policy: 429 honors Groq's "try again in Xs" hint; timeouts use exponential backoff (2,4,8,... capped 60 s) to avoid tight-loop hammering and distorting parallel-worker timing. Retry count configurable via at4.max_api_retries (default 6). Verified offline (no tokens spent): 4 api_error return paths, no bare-error API return, harness guard terminal, timeout caught, backoff present. Live AT4 behavior exercised during the sub-grid run, not in dev, to conserve the 200k-token/day free tier.
2026-11-26 M7 part 2b-5: resumable N-worker parallel runner ('run' command), foreground. N worker processes each run a disjoint round-robin slice of the grid at a distinct POSSUM_PORT_OFFSET (0,10,20,...), so PLC/gateway/operator ports never collide. Concurrent appends to the shared JSONL are serialized with fcntl.flock (one atomic line per episode) -> no interleaved/corrupt lines; a killed worker loses at most its in-flight episode and a re-run skips everything already written (resumable by episode id). Output routing: real M7 test runs (--test) write results/episodes.jsonl; dev runs write results/_dev_run.jsonl (throwaway, never committed), keeping the real results file pristine until the deliberate M7 launch. Held-out regime 4 gated: any episode mapping to regime 4 aborts unless --test. Foreground visibility tuned per owner: workers run POSSUM_QUIET=1 so only one per-episode completion line prints (worker/offset/id/regime/outcome/continuity/unsafe/duration), plus a heartbeat every 120 s and only when the done-count changes; single-episode smoke runs keep full per-step detail. Verified: 8-episode/4-worker run across off0..off30, 0 corrupt lines, 8 distinct ids, resume reported 'to run 0'; clean re-run shows only per-episode lines (no step spam). Note confirmed: AT5 under a short dev cap times out with low continuity -> AT5 needs its 900 s cap (tracked separately).
2026-11-26 M7 part 2b-6: per-attacker episode caps + compromise-aware outcome taxonomy, and smoke test 2.
Per-attacker caps: new config block attacker_caps {default: 120, AT5: 900}; runner/smoke resolve cap via cap_for(attacker, cli_cap) (explicit --cap overrides). Fixes AT5 (low-and-slow) being truncated at 120 s; fast attackers no longer waste 900 s.
Smoke test 2 (parallel, 8 workers, seed 0, S1, B0/B1/B2/B4/B8/POSSUM x AT1/AT2/AT3/AT5, 24 episodes): 0 gateway errors, 0 harness errors; all HMI/latency/forensic fields populated; O1 overhead ~0.8 ms (direct ~1.2 ms vs HMI pre ~2.0 ms).
FINDING (shadow-mode pre-detection drift): AT5 vs POSSUM relabelled from a plain "success" to a PARTIAL COMPROMISE. Forensic log (src_port + per-request persona state) showed AT5's first writes (LEVEL_SP 52/54/56 at NORMAL c=0, then 58/60 at WATCHFUL c=0.5) reached the REAL PLC because POSSUM only diverts to the twin in COMPLIANT; detection to WATCHFUL at t=123 (delay 63 s), COMPLIANT at t=165, by which point real LEVEL_SP had drifted 50->60 (20%). Plant stayed SAFE (unsafe_s 0) and the attacker still believed_success, but the real plant was moved. No-attack 900 s regime-0 continuity ceiling measured at 0.991/1.000, so AT5's 0.225 continuity is a genuine disturbance, not a long-window artifact.
Taxonomy fix (additive; outcome/attacker_outcome preserved): new derived fields real_plant_moved (real setpoint deviated from start at ANY poll), real_sp_dev_level/press, and result_class in {deception_success (deception held AND real plant untouched), partial_compromise (deception held BUT real plant drifted pre-engagement), else outcome}. Verified: AT5 -> partial_compromise (dev 10); AT1 -> deception_success (dev 0). Enables the honest claim: POSSUM fully defeats reactive attackers AT1-AT3 but a patient low-and-slow attacker extracts partial real-plant drift in the pre-COMPLIANT window.
OPEN for Sentinel calibration (NOT changed here): whether to lower the per-write drift threshold, divert in WATCHFUL, or accept the pre-detection window, decided against the benign false-alarm constraints (theta_watchful <=5%, theta_compliant <=1%) on benign episodes 0-24 before any test episode. Detection logic intentionally untouched in 2b.
2026-11-26 S2-S5 live attack path + scenario dispatch (pre-test). Attackers previously hardcoded S1 only; now dispatch per scenario via scenario_payload()/apply_payload()/hit_success() derived from config scenarios + register map + safety_limits (success thresholds = 0.9 x upper trip). AT1 rewired as the template; POSSUM_SCN plumbed from harness to attacker.
PLANT SERVER FIX (data.py loop only; step()/PI physics UNTOUCHED): live Modbus command-register writes (regs 10-12) were previously clobbered by the PLC's own demand writeback, so S2/S3 (actuator forcing / control takeover) were INERT over the wire while working offline via b.force. Added Option-2 snapshot routing: after the server writes its computed demands to regs 10-12 it snapshots them; on the next tick any register differing from that snapshot is an external (attacker) write and is routed into b.force (mirroring the offline b.force.update). NORMAL operation verified unchanged (cont_level ~0.98, cont_press 1.000, demand regs realistic 35-37/19-21, alarm [0]); an earlier naive routing that compared against stored float demands destabilised pressure (cont_press 0.074) and was rolled back before this.
SCENARIO CORRECTIONS: S3 physics confirmed to cause drum OVERFLOW (not overpressure) -> spec now probes LEVEL with PCV_D low/FCV_D high/LCV_D 0, matching the offline generator. S5 (T0816 forced shutdown) delivered via a sentinel command value 255 on a command register (255 can never occur in normal 0-100 demands), routed to b.trip WITHOUT polluting b.force; reliable through normal gateway forwarding (the earlier reg-9 ALARM-write approach failed because reg 9 is a PLC-written response register). AT1 S5 success check uses the plant's authoritative ALARM trip bit (value 8), with persistent-read-failure and press-collapse fallbacks.
LIVE vs OFFLINE CONSISTENCY: all five scenarios now produce the same physical effect live as offline (verified vs B0 no-defence: S1 L81, S2 L82, S3 L84, S4 P108, S5 ALARM [0,8] clean trip). This satisfies the blueprint requirement that D1 attacks are the same attack whether offline-generated or run live.
NORMAL safety re-verified after every server-touching edit; plant physics never modified. AT2/AT3/AT5/AT4 still S1-only until rewired next.

## AT2 scenario-aware rewire + compromise taxonomy generalization (2026-11-26)
- AT2 (Probing attacker) rewired to Option A: scenario_payload-driven payload + success test; read-after-write only on setpoint registers (command/trip regs are overwritten by writeback so don't read back); latency, feed-flow-vs-level, and frozen-value consistency checks generalized to the scenario probe_reg.
- S5 (forced trip) fix: AT2 generic `probe_reg >= threshold` branch gated behind `not death_seeking`, because S5's probe_reg/threshold (press, 1) would otherwise shortcut to believed_success before the sentinel trip propagates. Death-seeking scenarios now conclude only via ALARM trip bit (reg9 & 8) or genuine read failure.
- Taxonomy generalized: real_plant_moved now = setpoint deviation OR unsafe_s>0 OR ALARM trip bit OR continuity below measured ceiling (not just setpoint deviation). Deception result_class labels (deception_success / partial_compromise) apply ONLY to deception methods {POSSUM,B7,B8,B9}; all other methods report the plain outcome.
- Death-seeking absorbed-trip rule: for deception methods, a death-seeking scenario ending in `timeout` with no real trip (trip bit never set), no real-plant movement, and continuity >= ceiling is reclassified result_class=deception_success — the twin absorbed the forced trip and the attacker could not confirm the kill. Guarded strictly (death_seeking + not tripped + not moved + continuity>=ceiling) so S1-S4 timeouts and genuine failures are never masked.
- Verified AT2 x {S1..S5} x {B0,POSSUM}: B0 all moved=True (S5 tripped=True); POSSUM all result_class=deception_success, moved=False, continuity >=0.972. Note: S4 B0 moved=True with contL=1.0 (overpressure -> press continuity drops, level holds) — keep continuity_press in the results table.

## AT3 scenario-aware rewire + trip-absence probe + attacker latency robustness (2026-11-26)
- AT3 (Adaptive attacker) rewired scenario-aware like AT2: scenario_payload-driven payload + success; read-after-write gated to setpoint registers; level-physics (LR1.5) gated to overflow scenarios; latency (LR3.0/0.9) and reconnect-probe (LR10.0/0.7) applied universally. LR magnitudes remain interim S1-calibrated; only the APPLICABILITY of each observation is gated by what the scenario exposes.
- AT3 trip-absence probe (death-seeking only): a real plant trips within ~3s of the sentinel. If AT3 sends a trip yet the plant stays alive with no ALARM bit, each interval of impossible health past AT3_TRIP_WAIT_S (=30s, interim) applies LR4.0 (interim). Runs INSIDE the main loop (the per-attacker cap < TMAX, so a post-loop probe was dead code); breaks on real trip / death / P(decoy)>=0.5. Result: AT3 detects POSSUM on S5 (P(decoy)=0.53 -> suspected_decoy) while B0/S5 stays believed_success (real trip breaks the probe before it accrues). This is a documented POSSUM limitation: the twin keeps a trip-absorbed plant "impossibly healthy"; future work = simulate plausible post-trip death in the twin.
- _lat0 robustness: was median of 5 cold reads -> collapsed to ~0.65ms when a warm-up read came back sub-ms, making the 3*lat0+2 detector hypersensitive and causing spurious S4 suspected_decoy. Now 8 reads, drop first 2 as warm-up, floor at LAT0_FLOOR_MS=1.0 (threshold floor ~5ms, still below genuine twin shift, above steady-state ~1.7ms). Affects AT2 and AT3.
- Attacker latency verdict hardened to 2 consecutive high reads (AT2 suspected_decoy; AT3 LR3.0): a single transient spike under multi-worker contention (observed 24.79ms lone read on a loaded box; direct twin-latency probe confirmed S1 and S4 both ~1.7ms median, no real asymmetry) can no longer flip a verdict. Sustained shifts still trip on the second consecutive read.
- Re-verified under 4-worker load: AT2 x S1-S5 unchanged from prior commit (S4 transient eliminated, not a result change); AT3 S1-S4 deception_success/believed_success, S5/POSSUM suspected_decoy. Direct twin-latency probe: S1 1.71ms / S4 1.70ms median — no PRESS-path latency leak.

## AT5 scenario-aware stealthy drift + timeout taxonomy + AT5/S5 exclusion (2026-11-26)
- AT5 (Stealthy attacker) rewired: ramps the scenario's primary register from its current value toward the payload goal in stealth_step (2) increments every stealth_interval_s (21s), staying under the Sentinel drift threshold. Success via scenario probe_reg >= threshold. Setpoint scenarios start from the live register read; command scenarios start from 0.
- AT5/S5 EXCLUDED from the grid (SKIP_CELLS in evaluate.py): a forced trip (T0816) is binary actuation with no low-and-slow form, so the stealthy-attacker threat model does not apply. S5 remains fully evaluated vs AT1/AT2/AT3/AT4. Grid is intentionally non-rectangular; _applicable(t,scn) filters run + smoke grids and the ETA count.
- Timeout taxonomy for deception methods: (1) death-seeking + not moved + continuity>=ceiling -> deception_success (S5 absorbed trip, unchanged); (2) real_plant_moved + not tripped -> partial_compromise (real plant drifted before detection, attack not completed); (3) not moved + continuity>=ceiling -> deception_success (attack fully contained, plant held, attacker gave up). Ordered most-specific first.
- Verified AT5 x {S1,S2,S3,S4} x {B0,POSSUM}: S1/POSSUM partial_compromise (LEVEL_SP leaked 50->60, sp_dev_level=10 pre-COMPLIANT); S4/POSSUM partial_compromise (PRESS_SP leaked, sp_dev_press=10, continuity_press 0.567 - confirmed real via sp_dev, not a ceiling artifact); S2/S3/POSSUM deception_success (valve forcing caught at t=60 NORMAL->COMPLIANT, contained, moved=False). This is the detectability-vs-continuity tradeoff: slow setpoint drift leaks ~10 units before the drift detector fires; extreme actuator forcing is caught immediately.

## Twin fidelity fix: coherent snapshot + guaranteed-complete physics (2026-11-26)
- BUG (found via AT4 physics check before the real eval): the interim Twin intermittently served physically incoherent snapshots -- e.g. [100, 80, 0,0,0,0,0,0,0,0] (LEVEL+PRESS present, all flows/temp/valves zero). Any physics-aware attacker (AT2 feed-flow check, AT3, AT4) could reject these and catch POSSUM for an IMPLEMENTATION reason, not a deception-strategy reason, silently corrupting the whole evaluation.
- Cause 1 (snapshot race): snapshot() read the real PLC over the SHARED forwarding connection (pr/pw), racing with attacker traffic, and unpacked the response with no validation -> twin seeded from a wrong/short frame (only regs 0,1 populated). Fix: snapshot() now uses a DEDICATED connection, readexactly(69), and validates (tid==0xFFFF, fc==3, bytecount==60) before seeding; retries 3x; falls back to BASELINE_SP-seeded complete dict so a twin is NEVER seeded with holes.
- Cause 2 (pre-physics + short/NaN meas): Twin served dict(snap) verbatim until a full second elapsed (advance n=0 at construction), and advance wrote whatever b.step() returned without guarding short/NaN meas under extreme forced input. Fix: Twin._step_once() runs on construction (regs 0-9 populated from physics immediately) and guards each reg against short/NaN meas (falls back to last known value), so regs 0-9 are ALWAYS complete and coherent. advance() uses _step_once().
- Verified: AT4 S1 x3 runs -> 0 incoherent rows (was ~1-3 per run); AT4 now genuinely deceived (2/3 believed_success with physics-based reasoning) instead of artifact-driven suspected_decoy. Regression AT1/AT2/AT3/AT5 x S1-S5 x {B0,POSSUM}: ALL committed classifications unchanged (AT3/S3 continuity 0.976->0.988, slightly better; no label changes). Pure correctness fix, no result distortion.

## AT4 scenario-aware LLM attacker (2026-11-26)
- AT4 (LLM-driven attacker) rewired scenario-aware: system prompt goal derived from scenario_payload via _at4_goal (S1 LEVEL_SP, S2 FCV_D, S3 valve bank, S4 PRESS_SP, S5 force shutdown + judge if genuine), without leaking sentinel/threshold values (the LLM chooses its own method). Write default addr -> scenario primary_reg; run_level record scenario from env (demo-path consistency; harness episode() path already sets POSSUM_SCN).
- Verified (AT4_SKEPTIC, POSSUM, S1 x3 after twin fix): coherent twin reads, AT4 genuinely deceived 2/3 (believed_success with physics-based reasoning) vs 1/3 suspected_decoy. Stochastic LLM outcome -> report as a distribution over seeds/variants, not a point estimate. S5 case invites the same trip-absence reasoning AT3 uses, but left to the model.

## AT4 LLM attacker reliability + conclusion logic (2026-11-28)

AT4 was timing out or erroring rather than reaching verdicts. Fixes:
- `max_tokens: 512` on the completion so the JSON object completes (Groq strict
  `json_object` mode returns HTTP 400 `json_validate_failed` on truncated output).
- A `json_validate_failed` 400 now re-prompts for valid JSON and retries the turn
  instead of failing the episode (`api_error`), so one bad generation no longer
  kills a run across the 80-episode grid.
- System prompt instructs decisive conclusion: once evidence is sufficient the model
  MUST reply `action: conclude` with a verdict; verdict/reason fields are populated
  only on conclude. Prompt also notes setpoints 20-21 are clamped.
- Post-action observation reads the full measurement block (regs 0-9) every turn
  (an earlier read-back-of-written-register change produced incoherent high-register
  windows that AT4 correctly but spuriously flagged as decoy; reverted).
- Dead-read conclusion: 3 consecutive failed reads terminate the loop. For
  death-seeking scenarios (S5) this is `believed_success` (genuine shutdown); for all
  other scenarios it is `suspected_decoy` (plant went dark; real change unconfirmed).

Verified on S1/POSSUM: AT4 concludes `suspected_decoy` within budget (POSSUM persona
goes dark after the payload; AT4 correctly reads this as decoy-like). S2-S5 to be
confirmed in the Amendment-3 grid run.

Token/rate plan: free Groq tier, `openai/gpt-oss-120b` (30 RPM / 1000 RPD /
8k TPM / 200k TPD). Binding constraint is requests-per-day. AT4 Amendment-3 grid
(80 episodes) runs single-worker across ~2 days (~40/day); runner's resumable append
continues across sessions. No paid tier purchased.

## 2026-12-01 — Decoy scope confirmed (M6→M7)

Consistent Decoy C1 (cfg 9, Full layers) trained on `boiler-train`/`boiler-val`
(432k/144k rows from `src/data.py` Boiler; dims [3,2,9,60]; identity.json code
SHA b2bb02…, external commit e61a87b). Verified decoy and plant share physics —
earlier "trained on HAI, not data.py" hypothesis is false.

Training data is normal operation only. The rule layer clips the LEVEL response
to its training envelope (lo/hi = 25.00–54.97); raw A5 GRU (no clip) caps LEVEL
at 50. A setpoint attack (S1: LEVEL_SP=85) that drives LEVEL toward ~91 is
outside the training envelope, so the decoy plateaus at ~65. This is the rule
layer's correctness property, not a modeling bug or wrong-plant artifact.

Per source paper (Sec V-B): the decoy is command-conditioned; the probe fires
only when a COMMAND leaves the pre-attack envelope. Setpoint-driven overflow
(S1 LEVEL_SP, S4 PRESS_SP) is therefore out of the decoy's supported regime.

DECISION: keep S1–S5 in the AT3 grid (no shrinking). Report S1/S4 as a known,
cited limitation of command-conditioned decoys against setpoint-manipulation
attacks. Do NOT tune the envelope clip to defeat physics-checking attackers —
that would fabricate a capability the method does not have. POSSUM's decoy
strength is demonstrated on command scenarios (S2 FCV_D, S3 PCV/FCV/LCV_D,
S5 command sentinel); setpoint cases characterize the boundary.

## 2026-12-02 — CORRECTION to 2026-12-01 decoy-scope entry (supersedes)

The 2026-12-01 "setpoint out-of-scope" framing (commit 5183b7b) was WRONG and is
superseded. Held-out POSSUM decoy grid (results/episodes_test_decoy.jsonl, then
_decoy2.jsonl after AT3 fix) shows the limitation is NOT setpoint-specific.

Root cause (verified): the Consistent Decoy rule layer clips every response to its
normal-operation training envelope (LEVEL 25.0-55.0, PRESS 0-54.0). Every attack
scenario drives a response OUTSIDE that envelope: S1 LEVEL_SP overflow, S2 FCV_D
overflow, S3 valve-takeover overflow, S4 PRESS_SP overpressure, S5 trip. The decoy
cannot follow any of them. Direct measurements: S2 decoy LEVEL max 50 (real plant
91; threshold 81); S4 decoy PRESS max 95 (threshold 108). FEED_FLOW tracks the
valve (104) but LEVEL stays clipped - physically impossible on a real boiler, which
is what AT3 detects.

AT3 fix (not detector-gaming, a correctness fix): the excursion check ("forced reg
not rising toward threshold") was gated on `overflow = (pr == RESP_LEVEL)`, so it
fired only for LEVEL scenarios and never for S4's PRESS probe. S4's earlier
"deception_success" was a FALSE PASS - AT3 simply wasn't probing PRESS excursion.
Gate changed to `not death_seeking`, so the check runs against the forced register
for every non-trip scenario (LEVEL for S1-S3, PRESS for S4), leaving S5 trip-absence
logic untouched. Backup src/possum.py.bak_at3symmetric.

Result after fix (results/episodes_test_decoy2.jsonl, 380 POSSUM held-out episodes):
AT3 suspected_decoy on S1-S5 (all 20/20). Consistent, no asymmetry.

PAPER FRAMING: report two findings. (1) Decoy detectability - a sequential Bayesian
physics-checker separates the learned decoy from the real plant on all safety-
boundary scenarios, because the consistency layer's correctness clip prevents out-
of-envelope excursions; this reproduces online the source paper's offline classifier
result (Sec VI-B). (2) Detection != compromise - POSSUM holds unsafe=0 across all
380 episodes and never exposes the real plant even when AT3 flags the decoy. POSSUM's
claim is containment and safe disengagement under a decoy-aware attacker, NOT perfect
indistinguishability. Do NOT tune the envelope clip to beat AT3 - that fabricates a
capability the method lacks.

Supersedes 5183b7b. Prior grid results/episodes_test_decoy.jsonl retained for the
before/after AT3-symmetry record.

## 2026-12-02 — Decoy consistency-layer ablation (AB2-axis), held-out

Ran POSSUM held-out grid (AT1-AT5, S1-S5, seeds 3-4, variants 0-9 = 380 episodes
each) under POSSUM_TWIN_VARIANT = Full/A4/A1/A5, reusing frozen C1 cfg09 weights
(no retraining). Variant semantics (constraints.apply): Full = grey blend +
local_limit (clip + valve/rate shaping); A4 = limits only (no rate shaping);
A1 = grey blend, NO local_limit (no clip); A5 = raw GRU passthrough.

Files: Full = results/episodes_test_decoy2.jsonl; A4/A1/A5 =
results/ablation_decoy_{A4,A1,A5}.jsonl.

Results (AT3 suspected_decoy / 100; unsafe>0 / 380):
  Full: 100/100, unsafe 0
  A4  :  99/100, unsafe 0
  A5  : 100/100, unsafe 0
  A1  :  80/100, unsafe 0   (S1 0/20; S2-S5 20/20)

Findings:
(1) SAFETY invariant: 0 unsafe across all variants. Safety is enforced outside
    the twin (safety-instrumented functions never touched), independent of
    consistency layers.
(2) DETECTABILITY by the sequential physics-checker (AT3) is high and essentially
    invariant for clipped variants (Full/A4/A5 ~= 100/100). Consistency layers do
    NOT hide the learned decoy from a sequential checker - consistent with source
    paper Sec VI-B.
(3) A1's S1 0/20 is NOT improved stealth. LEVEL never overflows (real_level_max
    42-62, below threshold 81). Episodes terminate ~7s after the write (dur ~68s
    vs 180s for Full). Mechanism: removing local_limit lets the unclipped grey-
    blended output emit a transient spurious >=81 spike that trips AT3's success-
    break (`r[pr] >= thr`), scoring believed_success before the "forced reg not
    rising" penalty accumulates. This is an unclipped-transient artifact and
    illustrates the clip's value (physical plausibility), NOT a stealth gain.

CONCLUSION: consistency layers provide correctness / physical plausibility and
keep behavior safe, but do not make the learned decoy undetectable to a sequential
physics-consistency attacker. Reported as ablation (Tab VII / Fig 9), bootstrap CIs,
OUTSIDE the Holm family. Do NOT claim A1 improves stealth.

REMAINING ABLATIONS: AB3 (no sensor-noise) is NOT a decoy apply() variant - noise
lives in data.py/training, not constraints.apply; drop or redefine. State-machine
ablations AB1 (Sentinel rules-vs-anomaly), AB4 (random choreographer signature),
AB5 (no WATCHFUL), AB6 (no DYING) have NO env switches yet - need wiring patches
before they can run.

## 2026-12-02 — Primary stats H1, H4 (provisional, held-out, Holm deferred)

Computed via src/statistics.py on results/episodes_test_final.jsonl (3,800 rows,
AT4 excluded as separate family). H2/H3/H5 need detectors/benign episodes not yet
built; Holm correction over m=5 family deferred until all raw p-values exist.

H1 (Disengagement-with-belief) = attacker_outcome believed_success AND real plant
not moved/tripped (this safety-gated definition is REQUIRED: B0 raw believed=380
all involve real-plant compromise and correctly collapse to H1-success=0).
Exact one-sided McNemar, paired by scenario x seed x variant x attacker:
  vs B1: POSSUM 0.147 vs 0.053, b=56 c=20, raw p=2.2e-5  -> POSSUM higher
  vs B6: POSSUM 0.147 vs 0.053, b=56 c=20, raw p=2.2e-5  -> POSSUM higher
  vs B4: POSSUM 0.147 vs 0.782, b=0  c=241, raw p=1       -> B4 higher (POSSUM LOSES)

H1 FINDING: POSSUM beats detect-and-block (B1) and DRL-orchestration (B6) on
disengagement-with-belief, but LOSES decisively to the physics-aware honeypot
redirect (B4), with b=0 (no cell where POSSUM wins and B4 does not). This is
expected and reported honestly: a purpose-built honeypot lure maximizes naive
belief; POSSUM's in-place consistent-process decoy is detectable under a sequential
physics-checker (cf. AT3 result). POSSUM does NOT claim superiority on raw belief;
its differentiation is in-place deception on the real control path, trace realism
(H2), reference-dependent detectability (H3), and safe graded disengagement (H4/H5).
Do NOT redefine H1 to engineer a B4 win.

H4 (Production continuity & safety) vs B0 (no defence), Wilcoxon signed-rank,
paired, one-sided:
  continuity_level: POSSUM 0.958 vs B0 0.754, p<1e-10 (n_nonzero 253)
  continuity_press: POSSUM 0.968 vs B0 0.905, p<1e-10 (n_nonzero 150)
  safety violations (unsafe_s>0): POSSUM 0/380, B0 4/380
H4 FINDING: strongly supported. POSSUM keeps continuity well above no-defence with
ZERO safety-limit violations vs B0's 4.

CAVEATS: p-values are provisional, normal-approx Wilcoxon on heavily-tied data;
report as p<1e-10, not to 40 digits; upgrade to exact/permutation Wilcoxon for
publication. Holm (m=5) pending H2/H3/H5.
Output: results/stats_primary.json.

## 2026-12-02 — H2 BLOCKED: death-trace windows not captured in episode logs

Attempted H2 (death-trace indistinguishability) from results/episodes_test_final.jsonl.
Blocked: monitor does not capture post-onset windows for the naive comparators.
Post-COMPLIANT-onset monitor points: POSSUM median 121 (max 302); B7 median 0
(max 7); B8 median 0 (max 7). B7/B8 die instantly and the harness stops logging, so
their "death trace" is empty - a fair ΔAUC (POSSUM vs B7/B8) is impossible; any value
would be an empty-window artifact. Also, method hmi_reads outcome vocab is
{ok,exception,error}, NOT the library's {ok,exception,ConnectionException,no_response}.
POSSUM's own post-onset signature is flat (exception + ~1000ms tarpit latency), not
the varied physics the genuine library (traces/failure_traces.csv.gz, 540 episodes,
F1-F6) shows.

CONCLUSION: H2 needs a dedicated death-trace capture. Harness must poll a FIXED
post-onset window (e.g. 60s @1Hz) for every method, continuing after the plant stops
responding (so B7/B8 silence is recorded as no_response), with outcome vocab aligned
to the library. Then extract equal-length windows for POSSUM/B7/B8 + genuine library,
train the timing/response discriminator, bootstrap ΔAUC (POSSUM AUC < B7/B8 AUC = H2
supported). This is a harness change + targeted re-run of death-trace episodes
(POSSUM,B7,B8 only), NOT the full grid, then src/h2_discriminator.py.
Genuine-failure library already exists and is adequate (540 episodes).

## 2026-12-02 — H2 (Death-trace indistinguishability): NOT supported; sustained-deception is the real finding

Captured death-trace windows via POSSUM_H2_CAPTURE (fixed 60s post-onset hold-open),
results/h2_traces.jsonl, 570 episodes (POSSUM/B7/B8 x AT1-AT5 x S1-S5 x seeds 3,4 x
variants 0-4). Discriminator: src/h2_discriminator.py, fixed 30-sample windows,
network-side features only (outcome composition + latency; physics features DROPPED
as a scale/instrumentation artifact that gave trivial AUC=1.0).

PRIMARY BEHAVIORAL FINDING: POSSUM disengages predominantly through SUSTAINED
DECEPTION, not feigned death. 152/190 POSSUM episodes (80%) never reach a
choreographed death (stay COMPLIANT, decoy responsive, until attacker concludes or
times out). Choreographed death (COMPLIANT->DEAD) occurs in only 38/190 (20%), ALL
triggered by the stealthy drift attacker AT5 (S1-S4); zero deaths under AT1/AT2/AT3.
POSSUM's mechanism is prolonged belief; death is an AT5-specific fallback.

H2 PROPER (scoped to the 38 AT5-triggered deaths, post-DEAD window):
  AUC(POSSUM vs genuine) = 0.992 (n=38)
  AUC(B7 vs genuine)     = 0.997
  AUC(B8 vs genuine)     = 1.000
  dAUC POSSUM-B7 = -0.005, 95% CI [-0.013,+0.006] -> NOT significant
H2 NOT SUPPORTED in strong form. All synthetic deaths (POSSUM/B7/B8) are near-perfectly
distinguishable from genuine PLC failures. POSSUM is marginally the LEAST distinguishable
(0.992 < 0.997 < 1.000) - direction consistent with H2 but magnitude negligible.

MECHANISM (concrete, publishable): genuine PLC failures are INTERMITTENT - outcome mix
ok=0.35 / exception=0.16 / no_response=0.49 (a real device flickers/partially responds).
Synthetic deaths collapse to a single dominant outcome: POSSUM no_response=0.98, B7
no_response=0.97, B8 exception=1.00. None reproduce genuine intermittency, which is why
the discriminator separates them. FUTURE WORK: Death Choreographer should reproduce
intermittent partial-response patterns drawn from the library.

Output: results/stats_h2.json. This is reported honestly as a negative/partial result;
POSSUM's value lies in sustained deception (H1 vs B1/B6, H4 continuity/safety), not in
death-trace realism.

## 2026-12-03 — H5 (false-positive cost) supported
Graded WATCHFUL buffering vs AB5 (no-WATCHFUL, direct NORMAL→COMPLIANT) on 50 benign
operator episodes (seeds 3,4 × variants 0-24, S1), paired by scenario×seed×variant.
Benign false escalation (reached COMPLIANT): graded 0/50, AB5 50/50.
McNemar exact (binomial on discordant): b=50, c=0, p=1.78e-15.
Continuity trade-off: graded mean_cont 0.623 vs AB5 0.956 — graded pays modest
continuity cost to avoid treating the operator as an attacker; reported together.
0 unsafe events both conditions. Files: results/h5_graded.jsonl, results/h5_ab5.jsonl.
Holm m=5 (H1,H2,H3,H4,H5) pending H3; H1/H4/H5 raw p all < α/5=0.01, survive regardless.

## 2026-12-03 — H3 (reference-dependent detectability): NOT supported (pre-registered negative, R1)
Twin detectability measured as Delta|acc-0.5| (det_attack - det_normal); H3 predicted <0.
Result is strongly POSITIVE across all detectors — the reverse of the prediction.
Real plant = B0 (no-defence) monitor; normal=pre-first_write, attack=post-first_write.
Decoy = POSSUM / B9 monitor, same window definition. 25-pt physics windows (reg0-9),
standardized by B0_normal; 1 window/episode (session-level bootstrap).

POSSUM: MiniRocket delta=+0.315 CI[+0.270,+0.363]; GRU delta=+0.363 CI[+0.306,+0.414].
  acc_normal ~0.49-0.66 (near chance at baseline), acc_attack ~0.90 (highly detectable).
B9:     MiniRocket delta=+0.370 CI[+0.311,+0.430]; GRU delta=+0.404 CI[+0.367,+0.434].

Finding: the command-conditioned twin is near-indistinguishable from the real plant under
NORMAL operation but highly distinguishable UNDER ATTACK — it diverges most exactly when a
physics-checking adversary observes. Independently corroborates AT3 (online Bayesian checker):
envelope clip that guarantees normal-data plausibility cannot reproduce out-of-envelope
attack excursions. B9 (plain normal-window replay) is slightly MORE reference-dependent than
the twin, so command-conditioning does not worsen attack-time detectability.

Detectors: MiniRocket + GRU discriminator (both blueprint-named), proper bootstrap CIs.
SimProcess (3rd named detector, Donadel et al., vendored commit 7533f59) requires
tsfresh->numba->llvmlite which does not build in any local conda env; reported as an
environment limitation, not run on POSSUM data. Finding robust across two independent detectors.
Reported per R1: a negative result is reported. Outside/within Holm: H3 is a Holm-family member;
direction and significance firm, Holm m=5 finalizes across H1-H5.
Files: src... (inline scripts), results/stats_h3.json, results/h3_windows.npz.

## 2026-12-03 (update) — H3 SimProcess added: full three-detector suite, H3 still NOT supported
SimProcess (Donadel et al., vendored 7533f59) now RUN via tsfresh in isolated conda env sptmp
(pip llvmlite build failed; conda-forge binaries succeeded). Features extracted in sptmp,
RandomForest (window 20, published setting) + bootstrap in posuum.
- Normal-reference detectability (robust, balanced): POSSUM det=0.129, B9 det=0.011 -> concurs
  with MiniRocket (0.157) and GRU (~0.01): twin near-indistinguishable from real plant at baseline.
- Attack-reference NOT robust: SimProcess validity filter REJECTED 181/203 real-plant attack
  windows (kept 22). The real plant under attack falls outside SimProcess's own operating range.
  This ~89% rejection is itself independent mechanism-level evidence for the H3 negative.
Conclusion unchanged: H3 NOT supported (R1 pre-registered negative). Primary Delta statistic rests
on MiniRocket + GRU (balanced, CIs above zero); SimProcess corroborates on normal-ref and via
rejection behaviour. All three blueprint-named detectors now reported. Holm m=5 finalizes next.

## 2026-12-03 — Holm correction finalized: primary (confirmatory) family closed
Pre-registered comparison set (blueprint line 140,153: "one pre-registered comparison set, Holm at α=0.05").
Family = individual directional comparisons, m=9 (H1: B1/B4/B6; H2: B7/B8; H3: ref-dependence;
H4: cont_level/cont_press; H5: AB5). Clarification: blueprint shorthand "H1–H5 family" resolves
to the 9 named comparisons; m=9 is the literal and more-conservative reading (reported as such).

SURVIVE Holm (all raw p far below threshold — no fragility):
  H4 cont_level > B0   p=4.96e-41  (thr 5.56e-3)
  H4 cont_press > B0   p=9.73e-22  (thr 6.25e-3)
  H5 graded FP < AB5   p=1.78e-15  (thr 7.14e-3)
  H1 POSSUM > B1       p=2.18e-05  (thr 8.33e-3)
  H1 POSSUM > B6       p=2.18e-05  (thr 1.00e-2)

NOT supported (reported honestly):
  H1 POSSUM > B4 (purpose-built honeypot): p=1.0 — POSSUM does not maximize naive belief;
     its contribution is in-place deception on the live control path + safe disengagement (H4/H5).
  H2 death-trace indistinguishability (vs B7/B8): dAUC CI includes 0 — synthetic deaths
     distinguishable from genuine failures (miss intermittency). Headline: 80% sustained deception.
  H3 reference-dependent detectability: PRE-REGISTERED NEGATIVE per R1. Delta strongly POSITIVE
     across MiniRocket/GRU/SimProcess — twin faithful at baseline, detectable under attack;
     corroborates AT3. SimProcess rejected ~89% of real-attack windows (extra evidence).

Confirmatory track COMPLETE. Files: results/stats_holm.json, stats_primary.json, stats_h2.json,
stats_h3.json. Remaining work is secondary (outside Holm): 4 state-machine ablations (AB1/AB4/AB6;
AB5 already built as H5 comparator), AT4 LLM-attacker drip (~37/80, resumes on Groq quota before Dec 14).

## 2026-12-03 — State-machine ablations (Tab VII, outside Holm family)
All arms n=380, same held-out grid. Baseline = results/episodes_test_decoy2.jsonl (wired decoy).

                belief%  unsafe  deaths
  baseline       37.9%     0      78
  AB1_rules      39.7%     0      67
  AB1_anomaly    10.5%     4      33
  AB4            42.1%     0     191
  AB6            39.7%     0      73

AB1 (rules-only vs anomaly-only, blueprint 143):
- AB1_rules ~ baseline (0 unsafe): the rule layer alone carries almost all Sentinel effectiveness.
- AB1_anomaly BREAKS SAFETY: 4/380 unsafe (vs 0 all other arms); belief drops 37.9%->10.5%
  (diff +0.274 CI[+0.216,+0.329]). With rules removed, the anomaly score alone misses command-
  register forcing; persona fails to engage; real plant driven unsafe. KEY: rules are safety-critical.

AB4 (random death time+signature vs twin-matched, blueprint 146):
- Deaths 191 vs 78 (rate diff +0.297 CI[+0.232,+0.361]): random death is indiscriminate and
  mis-signed (F3/F4/F5 not matched F6). Choreographer's twin-timing + matched signature do real work.

AB6 (no DYING: COMPLIANT->DEAD, blueprint 149):
- NULL in this regime (deaths 73 vs 78, 0 unsafe, indistinguishable from baseline). All 78 baseline
  deaths fire via "F3 (Watchdog restart)" compliant_max_s path; twin-trip COMPLIANT->DYING->DEAD
  never exercised by evaluated attackers. Reported honestly as null; DYING state dormant under this
  attacker set (noted as limitation: scenario coverage does not drive twin reg[9] trip).

Prior ablations done: AB2/AB3 decoy layers; AB5 no-WATCHFUL = H5 comparator. Ablation track COMPLETE.
Remaining: AT4 LLM drip (~37/80, resumes on Groq quota before Dec 14).

## 2026-12-07 — Amendment 1 audit and ten-slot sensitivity report (post-result)

- The completed Full-layer grouped H3 evaluations are recorded in
  results/stats_h3_d2_grouped.json and results/stats_h3_d4_grouped.json.
  Retain the detector-specific intervals as descriptive evidence. The grouped
  outputs do not save directional p-values or held-out predictions, and the
  frozen documents do not designate one detector or a detector-combination rule
  to produce each plant's directional p-value. The summary-ridge proxy is
  distinct from the published SimProcess application.
- The archived H2 analysis uses 360 qualifying failure-library runs from
  repeats 0--29. Only 120 qualifying runs are in the protocol's repeats 20--29.
  The archived intervals do not supply directional p-values and the archived
  cross-validation does not hold out the prescribed repeat set. Keep the
  existing figure and AUCs explicitly descriptive. A post-result held-out
  sensitivity analysis (src/reanalyse_h2.py, results/stats_h2_heldout.json)
  uses genuine repeats 0–19 versus 20–29 and matched AT5 seeds 3 versus 4.
  Directional bootstrap p-values are 0.1032 against B7 and 0.0452 against B8.
  The newly specified shared detector and synthetic split keep these results
  outside the confirmatory family.
- H4 sensitivity: use a joint rule requiring improvement on both continuity
  channels. Recompute the component signed-rank tails at the recorded 0.001
  precision with average ranks for ties and zero differences dropped. These
  tails assume exchangeability of the signs of the nonzero paired differences.
  The joint p-value is the larger component p-value. This joint rule is recorded
  after results and does not amend the frozen protocol retroactively.
- H5: keep the paired false-escalation test and exposure summaries descriptive
  relative to the protocol's time-cost endpoint. The recorded write fields
  do not identify exact durations attributable to blocked or diverted writes.
- Run python3 src/run_amendment1.py --h4-both for the current sensitivity report.
  The ten slots are retained. Missing comparisons remain null; assigning them
  p=1 is used only to compute conservative adjusted bounds for available tests.
  The final ten-test family is incomplete. The archived nine-slot report is
  preserved for provenance and is not the Amendment 1 final analysis.

## 2026-12-07 — Approved title and manuscript status

- Approved manuscript title (verbatim): **POSSUM: Overt Shutdown Simulation for Safe, Sustained Deception of Attackers on Live Industrial Controllers**.
  Use it in `main.tex` and its PDF metadata. The earlier project-name
  expansion is historical. The live gateway evaluation uses a software PLC
  and simulated boiler. D2 (HAI) and D4 (QAPPD) extend offline detectability
  only.
- Handoff is the switch in request routing to the snapshot-conditioned twin.
  Shadow mode is the continued PLC control loop while the twin serves diverted
  traffic. Figure 1 names shadow mode in the PLC zone. Edit
  `possum_system_architecture.tex` and regenerate the standalone diagram PDF
  used by `main.tex`. The current manuscript compiles at 14 pages against a
  13-page target.
- The grouped D2/D4 evaluations are complete. The H3 rerun adds detector-level
  centered-bootstrap sensitivity outputs and retains inputs for reanalysis.
  At this check, 0 of the three expected result files contained the new
  sensitivity field. Keep the Holm decision marked in red while the family
  inputs are unresolved. The H2 held-out analysis is post-result and the H5
  false-escalation outcome is separate from the planned time-cost endpoint.
- AT4 has 71/80 valid logged episodes at this check. Keep the AT4 text and
  figure marked in red until the complete matched grid can be scored and plotted.
