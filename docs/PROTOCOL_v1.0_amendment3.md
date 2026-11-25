# Protocol v1.0 - Amendment 3 (pre-test): AT4 (LLM-driven attacker) sub-grid
Reason: API budget. Free-tier provider limits (200,000 tokens/day) allow ~10 AT4 episodes/day.
1. AT4 runs with the skeptical prompt only (warned of possible decoy; must verify before concluding).
   The naive prompt appears only as a pilot observation.
2. Methods: POSSUM vs the H1 (Disengagement-with-belief) comparators B1 (Detect-and-block),
   B4 (Physics-aware honeypot redirect), B6 (DRL deception orchestration).
   Grid: scenarios S1-S5 x test seeds 3-4 x 2 payload variant(s) = 20 paired episodes per comparison; 80 episodes total.
3. Test: exact one-sided McNemar per comparison, Holm within the AT4 family (m = 3), alpha = 0.05.
   The primary family (m = 10) is unchanged and rests on AT1, AT2, AT3, AT5 over the full grid.
4. Power: assumed p10 = 0.60 (POSSUM success, comparator failure), p01 = 0.05, from pilot evidence
   (B1 never fooled AT1-AT3; POSSUM fooled all pilot attackers). Exact power with 20 pairs = 0.85.
   Sensitivity: power at p10 = 0.40 is 0.49; reported as a limitation if the observed effect is smaller.
5. Model fixed: openai/gpt-oss-120b via Groq, temperature 0; model id and date logged per episode. No model switching mid-grid.
