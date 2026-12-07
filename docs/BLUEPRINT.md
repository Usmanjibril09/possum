# POSSUM — Research Blueprint
**Approved manuscript title:** POSSUM: Overt Shutdown Simulation for Safe, Sustained Deception of Attackers on Live Industrial Controllers

Original project-name expansion: Process-preserving Overt Shutdown Simulation Under Malicious control.
Use the approved manuscript title verbatim on the title page and in PDF metadata. The
gateway experiments use a live software PLC loop in a simulated boiler testbed.
See `DECISIONS.md` for the dated manuscript and analysis status.
Version 0.1 (draft). Frozen as protocol v1.0 at milestone M4 (Protocol frozen), before any held-out data is opened.
Target: IEEE Q1 journal (TII / TIFS / TDSC / IoT-J).

---

## 1. Problem Statement
Industrial deception today either attracts attackers (honeypots, decoys) or blocks them
(IDS + firewall). Blocking reveals detection and invites escalation. Honeypots only work
if the attacker picks the decoy. Neither changes what the attacker believes about the
outcome of an attack already launched against a production controller.
Open gap: no IIoT defence makes an attacker believe their attack has succeeded and the
device is destroyed, while the real process keeps running safely.

## 2. Aim
Design, implement and evaluate a bump-in-the-wire gateway that, once it detects an
attack on a PLC, (i) feigns compliance, (ii) then feigns device death toward the
attacker's network view, while (iii) the real process continues under verified logic
in shadow mode, and (iv) the attacker's intended physical effect is recorded via a
digital twin.

## 3. Objectives
O1 Gateway: Modbus/TCP passthrough adding < 5 ms median latency per request
   (Step 2 baseline: 0.9–4.2 ms) and never exceeding the plant cycle time.
O2 Failure-trace library: network-side recordings of genuine PLC failures
   (process kill, hang, watchdog restart, exception storm, link loss, process trip).
O3 Persona state machine: NORMAL → WATCHFUL → COMPLIANT → DYING → DEAD → RESURRECTED.
O4 Twin Sandbox: Consistent Decoy [prior work] retrained on the soft-PLC plant,
   warm-started from the last real samples at the COMPLIANT handover.
O5 Death Choreographer: selects failure signature and time of death from the
   twin-predicted payload effect time.
O6 Evaluation against baselines, ablations and pre-registered statistics.

## 4. Contributions (claimed only if supported by results)
C1 Concept and formal model of feigned compromise: attacker belief of success,
   disengagement, and death timing as an optimal-stopping problem.
C2 POSSUM architecture: a retrofittable gateway separating the network face
   (persona) from the field face (shadow control).
C3 First public library of network-side genuine PLC failure traces.
C4 Evaluation showing whether a decoy that is detectable against normal operation
   becomes harder to detect against attack-condition and failure references.
C5 Open, pre-registered, reproducible release (code, protocol, decision log).

## 5. System Model
Components (all inside src/possum.py):
- Sentinel: hybrid detector (rules + anomaly score) → confidence c_t ∈ [0,1].
- Persona Manager: state machine driven by c_t, thresholds θ1 < θ2.
- Shadow Controller: real PLC runs golden logic; attacker writes blocked
  from WATCHFUL onward unless whitelisted.
- Twin Sandbox: receives attacker writes in COMPLIANT; produces all attacker-visible reads.
- Death Choreographer: emits a failure signature drawn from the O2 (Failure-trace library) library.
- Forensic Recorder: packets, writes, twin-predicted physical effect.
- Resurrection Protocol: authenticated operator channel (separate port + HMAC).

State semantics:
| State | Attacker writes go to | Attacker reads come from | Real plant |
|---|---|---|---|
| NORMAL | PLC | PLC | normal |
| WATCHFUL | PLC if whitelisted, mirrored to twin | PLC | normal |
| COMPLIANT | twin only | twin | golden logic |
| DYING | twin | twin + degradation signature | golden logic |
| DEAD | dropped | failure signature (timeouts/exceptions) | golden logic |
| RESURRECTED | operator-authorised only | PLC | golden logic |

Safety invariant: safety instrumented functions are outside POSSUM and never touched.

## 6. Threat Model
Attacker goal: cause a physical effect (overflow, overpressure, damage) and confirm success.
Capabilities by class:
- A1 Network-only: reads/writes Modbus registers, observes responses and timing.
- A2 Network + HMI/historian: also sees the operator view; twin must feed it consistently.
- A3 Independent physical observable (camera, downstream sensor): out of scope except
  for the true-safe-stop fallback, reported as a limitation.
Attacker success check (scripted, per scenario): the target tag reaches the payload
threshold, or the device becomes unresponsive after the payload, as the attacker expected.
Attacker knowledge for detectability tests: may hold long recordings of normal operation
(worst case) or only attack-time observations (realistic case). Both are reported.
ATT&CK for ICS mapping:
| Scenario | Technique |
|---|---|
| S1 (Setpoint manipulation) setpoint manipulation | T0836 Modify Parameter |
| S2 (Actuator forcing) actuator forcing | T0855 Unauthorized Command Message |
| S3 (Control takeover) control takeover sequence | T0831 Manipulation of Control |
| S4 (Logic overwrite) logic overwrite (register-level emulation) | T0843 Program Download |
| S5 (Forced restart/shutdown) forced restart/shutdown | T0816 Device Restart/Shutdown |
Out of scope: TCP/IP stack fingerprinting, firmware attacks, RF, insider operators.

## 7. Hypotheses (draft; thresholds fixed at M4 (Protocol frozen))
All one-sided tests, family-wise Holm correction, α = 0.05.
| ID | Statement | Unit | Test |
|---|---|---|---|
| H1 (Disengagement-with-belief) | POSSUM gives a higher disengagement-with-belief rate than B1 (Detect-and-block), B4 (Physics-aware honeypot redirect) and B6 (DRL deception orchestration) | attack episode, paired by scenario × seed | exact McNemar |
| H2 (Death-trace indistinguishability) | Discriminator AUC separating POSSUM death traces from genuine failure traces is lower than for naive personas B7 (Naive death persona)/B8 (Static fault persona) | trace window, block bootstrap | paired bootstrap ΔAUC |
| H3 (Reference-dependent detectability) | Twin detectability is lower against an attack-condition reference than against a normal-operation reference | window, block bootstrap | paired bootstrap Δ|acc−0.5| |
| H4 (Production continuity and safety) | Under attack, POSSUM keeps production continuity higher than no defence, with zero safety-limit violations | episode | Wilcoxon signed-rank; violations reported as counts |
| H5 (False-positive cost) | False-positive cost of the graded machine (WATCHFUL first) is lower than direct escalation to COMPLIANT | benign engineering episode | Wilcoxon signed-rank |

Effect sizes: paired differences with 95% bootstrap CIs (10,000 resamples) and rank-biserial r.
Negative results are reported, not removed.

---

## 8. Datasets and Splits
D1 Soft-PLC plant (generated by src/data.py)
- An HAI-like boiler loop with 3 actuators (valves/pump) and about 10 response tags, sampled at 1 Hz.
- Process and sensor noise are fitted so the plant is not artificially smooth (a lesson from the prior work).
- Normal operation is 200 h across 5 operating regimes, with time-ordered splits of 60/20/20 (train/val/test).
- The test regime set includes one regime never seen in training, to test regime drift.
- Attack episodes cover S1 (Setpoint manipulation)–S5 (Forced restart/shutdown) × 10 payload variants × 5 seeds. Benign engineering episodes (setpoint
  tuning, maintenance writes) cover 50 episodes for H5 (False-positive cost).
D2 HAI 23.05 (P1 boiler) for twin fidelity under recorded attacks, using the same splits and
  masks as the prior work. HAI 22.04 serves as the cross-time test.
D3 Failure-trace library (O2 (Failure-trace library)), recorded at the gateway against the real soft PLC.
- Failure modes F1 (Process kill)–F6 (Process trip) are process kill, hang (TCP open but no reply), watchdog restart,
  exception storm (codes 0x04/0x06), link loss and process trip with an alarm register.
- Each mode is recorded 30 times under 3 polling patterns of the attacker client.
- Splits are by recording session, never by window.
Rule: held-out test sets are opened once, after protocol v1.0 is tagged.

## 9. Baselines (10)
Grouped by defence family. Every baseline runs the same Sentinel, so the only thing that changes is the response after detection.

Response-free and blocking
B0 No defence: the attack reaches the PLC.
B1 Detect-and-block: the Sentinel drops malicious writes and the attacker sees exception 0x01.
B2 Tarpit: responses are delayed more and more after detection (LaBrea-style), slowing the attacker without deceiving them.

Lure-based (current deception practice)
B3 Static honeypot redirect: the attacker session is moved to a low-interaction decoy (fixed register values, Conpot-style).
B4 Physics-aware honeypot redirect: the attacker session is moved to a high-interaction decoy with a process simulation (HoneyICS-style).
B5 LLM-emulated persona: protocol and process replies come from a language model (LLMPot-style), adapted to the soft PLC.
B6 DRL deception orchestration: decoys are deployed by a reinforcement-learning policy (D3O-IIoT [prior work]).

Feigned-failure variants (closest to POSSUM)
B7 Naive death persona: on detection, the gateway closes the TCP connection and refuses new ones.
B8 Static fault persona: on detection, every request immediately returns a fixed exception code (0x04), with no compliance phase and no timing logic.
B9 Replay compliance persona: attacker reads come from a recorded normal window, not the command-conditioned twin, and are then followed by the death signature.

Comparison roles: B1 (Detect-and-block), B4 (Physics-aware honeypot redirect) and B6 (DRL deception orchestration) are the H1 (Disengagement-with-belief) comparators (block, lure, state of the art). B7 (Naive death persona) and B8 (Static fault persona) are the H2 (Death-trace indistinguishability) comparators. B9 (Replay compliance persona) isolates the twin's contribution for H3 (Reference-dependent detectability). B5 (LLM-emulated persona) and B6 (DRL deception orchestration) are reimplemented from their published descriptions where no code is available, and are labelled as adaptations, not reproductions.

## 10. Ablations
AB1 Sentinel rules only (no anomaly score) and anomaly only (no rules).
AB2 Twin without consistency layers (bare GRU).
AB3 Twin without sensor-noise model.
AB4 Death Choreographer with a random signature and random time, instead of a
   twin-predicted time and a matched signature.
AB5 No WATCHFUL state: direct NORMAL → COMPLIANT escalation (also the H5 (False-positive cost) comparator).
AB6 No DYING state: COMPLIANT → DEAD immediately.
Each ablation removes one element and reuses the trained weights unless retraining is required.

## 11. Statistical Analysis Plan
- The primary family is H1 (Disengagement-with-belief)–H5 (False-positive cost) with one pre-registered comparison set, Holm-corrected at α = 0.05.
- Ablations and secondary metrics are reported with 95% bootstrap CIs and sit outside the Holm family.
- Seeds: 5 model-training seeds × 5 classifier seeds. Results are averaged within a unit before testing.
- Detectors: MiniRocket, the RNN discriminator and SimProcess (published and corrected settings),
  matching the prior work. A new detector, a timing/response classifier, is used for H2 (Death-trace indistinguishability).
- Moving-block bootstrap with 1 h blocks for plant windows and session-level resampling for traces.
- Power: a pilot on validation data sets episode counts for 80% power at the minimum effect
  size, fixed before M4 (Protocol frozen).
- Every deviation is logged in docs/DECISIONS.md with its date and reason, and post-result
  changes are marked as editorial.

## 12. Planned Figures and Tables
Fig 1 Deployment scenario and network face vs field face.
Fig 2 POSSUM architecture and state machine.
Fig 3 Example episode: attacker view vs real plant over time (belief, persona state).
Fig 4 Disengagement-with-belief by scenario and method (H1 (Disengagement-with-belief)).
Fig 5 Failure-trace discriminator ROC curves (H2 (Death-trace indistinguishability)).
Fig 6 Detectability against normal vs attack references (H3 (Reference-dependent detectability)).
Fig 7 Production continuity and safety margins (H4 (Production continuity and safety)).
Fig 8 False-positive cost by state (H5 (False-positive cost)).
Fig 9 Ablation heatmap.
Fig 10 Latency per request and per state.
Tab I Related-work comparison. Tab II Datasets and splits. Tab III Baselines.
Tab IV Pre-registered hypotheses. Tab V Main results. Tab VI Holm-corrected tests.
Tab VII Ablations. Tab VIII Failure-trace library statistics.

## 13. Workflow (five scripts)
src/data.py      plant simulation, episode generation, failure-trace recording, HAI preprocessing
src/possum.py    gateway, Sentinel, persona machine, shadow control, twin, choreographer, recorder
src/train.py     twin (Consistent Decoy) and detector training with fixed grids and seeds
src/evaluate.py  baselines, ablations, metrics, Holm-corrected statistics → results/*.json
src/figures.py   all figures and tables from results/*.json only
configs/config.yaml holds all paths, seeds, grids and thresholds. No hard-coded values in scripts.
Manuscript numbers come only from results/*.json.

## 14. Milestones
M1 Testbed and attack ............................... done
M2 Passthrough gateway .............................. done
M3 Boiler plant, attack/benign episodes, failure-trace library
M4 Protocol v1.0 frozen (git tag protocol-v1.0)
M5 POSSUM components integrated and unit-tested
M6 Twin retrained, detectors trained
M7 Full evaluation, ablations, statistics
M8 Figures and tables
M9 Manuscript, code and data release

## 15. Risks and Mitigations
R1 Twin detectable against normal references → H3 (Reference-dependent detectability) tests the attack-reference condition,
   with the sensor-noise model (AB3 (Twin without sensor-noise model)) as mitigation. A negative result is reported.
R2 Scripted attackers too simple → add an LLM-driven attack agent and a human red-team pilot.
R3 Soft PLC criticised as unrealistic → optional OpenPLC v3 replication in a Linux VM (UTM).
R4 Operator confusion → Resurrection Protocol, and an operator alert is mandatory in every state.
R5 Ethics/safety → simulation only. SIS untouched. Defensive framing.
R6 Overlap with prior paper → cite it as prior work and keep the method summary to one paragraph.

## 16. Reproducibility
- Python 3.11 venv (posuum) with requirements.txt pinned. The machine and OS are recorded in results.
- Fixed seeds. SHA-256 manifest for every stage output, verified before scoring.
- Append-only docs/DECISIONS.md. Git tags at M4 (Protocol frozen) and at submission.
- Public release of code, configs, protocol, decision log, failure-trace library and figure scripts.

## Evaluation design (tables)

### Tab III — Baselines and method codes
| Code | Description |
|------|-------------|
| B0 | No defence (attack reaches the PLC) |
| B1 | Detect-and-block (Sentinel drops malicious writes; attacker sees exception 0x01) |
| B2 | Tarpit (LaBrea-style progressive response delay) |
| B3 | Static honeypot redirect (Conpot-style low-interaction decoy) |
| B4 | Physics-aware honeypot redirect (HoneyICS-style high-interaction decoy) |
| B6 | DRL deception orchestration (D3O-IIoT port) |
| B7 | Naive death persona (closes TCP connection, refuses new ones) |
| B8 | Static fault persona (fixed exception 0x04, no compliance phase) |
| B9 | Replay compliance persona (reads from recorded normal window, then death signature) |
| POSSUM | This work |

B5 (LLM-emulated persona, LLMPot-style) is defined in the design but not included in the evaluated modes.

### Tab IV — Scenarios (ATT&CK for ICS mapping)
| Code | Name | Technique | Target | Effect |
|------|------|-----------|--------|--------|
| S1 | Setpoint manipulation | T0836 | LEVEL_SP | overflow |
| S2 | Actuator forcing | T0855 | FCV_D | overflow |
| S3 | Control takeover | T0831 | PCV_D, FCV_D, LCV_D | overpressure |
| S4 | Logic overwrite | T0843 | PRESS_SP | overpressure |
| S5 | Forced restart/shutdown | T0816 | ALARM | outage |

### Tab V — Evaluation coverage and configuration
| Item | Value |
|------|-------|
| Modes | B0, B1, B2, B3, B4, B6, B7, B8, B9, POSSUM (10) |
| Attackers | AT1 (scripted probe), AT2 (register flood), AT3 (Bayesian physics-checker), AT5 (stealthy drift); AT4 (LLM-driven) evaluated as a separate family |
| Episodes per mode | 100 each for AT1–AT3, 80 for AT5 (380 per mode) |
| Scenarios | S1–S5 |
| Seeds | 3, 4 (held-out test) |
| Variants | 0–9 |
| Episode length | 900 s |
| Regimes | 5 (held-out regime 4) |
| H3 detectors | MiniRocket, GRU, SimProcess |
