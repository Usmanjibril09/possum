# Protocol v1.0 - Amendment 2 (pre-test)
1. B6 (DRL deception orchestration) is evaluated as a policy inside the POSSUM harness:
   same attackers AT1-AT5, scenarios S1-S5, held-out seeds, and POSSUM metrics.
   Published D3O-IIoT numbers are not compared directly.
2. Action mapping (frozen): honeypot -> B4 (Physics-aware honeypot redirect), fake telemetry -> B3 (Static honeypot),
   isolation -> B1 (Detect-and-block), no-op -> B0 (No defence), IP shuffle -> B7 (Naive death) response.
3. Metric bridge: AMR and FAR of D3O-IIoT are computed for every method from episode logs,
   using the formulas of the D3O-IIoT paper. Descriptive only; not in the Holm family (m stays 10).
   Reward is not compared.
4. When the original MATLAB implementation is available: B6 = original architecture and hyperparameters
   retrained on D1 (Soft-PLC plant data) training episodes. Optional B6-orig = original weights via a
   flow-feature adapter, reported separately. The interim Python port is replaced before M7 test episodes.
