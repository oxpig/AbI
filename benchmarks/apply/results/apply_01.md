## Answer

Ten distinct CDR-H3 variants of `ab1.pdb` were generated with AntiFold, fixed-backbone
inverse folding restricted to `regions="CDRH3"`. The parental loop is `TFIDF`
(IMGT 105-107, 116-117; ANARCI, chain H, IGHV3-48*03 / IGHJ2*01). The ten redesigns,
best AntiFold score first, are `ATVDY` (1.2621), `TTVDY` (1.2677), `ATIDY` (1.2769),
`TTIDY` (1.2824), `ATVYY` (1.3031), `TTVYY` (1.3087), `ATIYY` (1.3179), `ATVRY` (1.3376),
`ATVEY` (1.3641), `TTIAY` (1.3894). The light chain and all heavy-chain positions outside
CDR-H3 are unchanged, verified by assertion over all 80 sampled sequences.

## What I ran

- `execute_anarci_number` (heavy chain from `ab1.pdb`) — confirmed chain_type H, quality
  GOOD, germline IGHV3-48*03 (83.7%); took the parental CDR-H3 `TFIDF`.
- `execute_run_antifold` (`pdb_file=ab1.pdb`, `regions="CDRH3"`, `num_sequences=20`,
  `temperature=0.2`, seed 110131765) — yielded only 5 distinct loops out of 20 samples.
  Also took `position_tolerance` for the five H3 positions: 2.54, 2.69, 3.75, 10.96, 2.18.
- `execute_run_antifold` (same, `num_sequences=30`, `temperature=0.25`, seed 60414732) —
  7 distinct loops; added `ATVEY` and `TTVYY`.
- `execute_run_antifold` (same, `num_sequences=30`, `temperature=0.30`, seed 938930720) —
  8 distinct loops; added `ATVRY`, `TTIAY`, `ATIYY`, completing the set of 10.

## Limits

- `temperature=0.2` alone could not deliver 10 distinct loops; the set required pooling
  three temperatures. Five variants come from T=0.20, two from T=0.25, three from T=0.30,
  and the higher-temperature loops are correspondingly less conservative.
- The variants are not independent designs. All ten share `F106T` and `F117Y`, and differ
  only at four of five positions — a consequence of a 5-residue H3. AntiFold cannot change
  loop length; length variation needs a generative tool (LICHEN, p-IgGen).
- No antigen is present in the structure, so "redesigned" means backbone-compatible, not
  affinity-improved. Nothing here predicts or preserves binding.
- AntiFold score is a model log-likelihood, not an experimental ranking; the ~0.13 spread
  across the ten is small and should not be read as a confident ordering.
- No developability screen was run (deselected at planning), so these loops are unchecked
  for deamidation, isomerization or other liability motifs. Note `D116` is lost in four
  variants and an Arg introduced in `ATVRY` — worth screening before use.
