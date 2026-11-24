# POSSUM — Project Charter (v0.1, draft, not frozen)

## 1. Problem
IIoT deception lures attackers but never makes them believe their attack
succeeded. Blocking reveals detection; honeypots require attackers to pick
the decoy.

## 2. Aim
A bump-in-the-wire gateway that, on detecting an attack on a PLC, feigns
compliance and then device death toward the attacker, while the real
process continues safely in shadow mode.

## 3. Objectives
O1 Gateway with <X ms added latency (set after measuring baseline)
O2 Library of genuine PLC failure traces (network-side view)
O3 Persona state machine: NORMAL→WATCHFUL→COMPLIANT→DYING→DEAD→RESURRECTED
O4 Twin Sandbox reusing Consistent Decoy [prior work]
O5 Evaluation vs. baselines: no defence, block, honeypot redirect

## 4. Draft hypotheses (to be frozen in protocol v1.0)
H1 POSSUM yields higher attacker disengagement-with-belief than blocking.
H2 Persona traces are less detectable against failure/attack references
   than against normal-operation references.
H3 Real-process production continuity during attack ≥ Y%, zero safety
   violations.
H4 False-positive cost in WATCHFUL is lower than in COMPLIANT/DEAD.

## 5. Threat model
A1 network only; A2 network + HMI; A3 + independent physical observable
(out of scope except true-safe-stop fallback). Map to ATT&CK for ICS:
T0843, T0836, T0855, T0831, T0816.

## 6. Testbeds & data
- OpenPLC v3 (Docker) + Python process model (HAI-like boiler loop)
- HAI 23.05 / 22.04 for decoy fidelity under recorded attacks
- QAPPD optional

## 7. Metrics
Disengagement-with-belief, discriminator AUC, production continuity,
safety violations, forensic yield, latency, false-positive cost.

## 8. Out of scope
Safety instrumented systems (never touched), real hardware, RF/UAV.

## 9. Milestones
M1 testbed + attack | M2 gateway | M3 failure traces | M4 frozen protocol
M5 components | M6 experiments | M7 paper
