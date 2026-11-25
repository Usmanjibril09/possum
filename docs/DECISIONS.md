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
