# Protocol v1.0, Amendment 1 (before any test data is opened)
Date: see docs/DECISIONS.md.

1. H3 (Reference-dependent detectability) is evaluated on three plants, not one:
   D1 (Soft-PLC plant data, boiler), D2 (HAI dataset, P1 boiler, release 23.05; 22.04 cross-time),
   and new D4 (QAPPD dataset, Quanser Aero 2, 100 Hz).
   D2 and D4 use the trained Consistent Decoy weights, splits and masks of the prior work, unchanged.
   Per-plant tests are reported. The Holm family grows from m = 8 to m = 10 (H3 on each of the 3 plants).
2. D2 and D4 are used for H3 only. H1, H2, H4 and H5 need a live plant and use D1 only.
3. EPIC is not used. The corrected SimProcess settings follow the prior work.
4. The twin on D1 is Consistent Decoy C1 with Full layers (cfg 9). On validation the layers cost 0.48 FIT points,
   mostly on FEED_FLOW through the generic range/rate limits. The rules are not retuned. AB2 (Twin without
   consistency layers) reports this cost at M7 (Full evaluation).
