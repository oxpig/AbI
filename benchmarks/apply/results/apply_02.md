## Answer
Ten distinct light chains were generated for the supplied heavy chain with LICHEN, which conditions generation on the given heavy rather than sampling lights independently. All ten number cleanly as human kappa V-domains (ANARCI, quality GOOD) with ten distinct CDR-L3s, spanning four germlines: IGKV3-15*01 (6), IGKV4-1*01 (2), IGKV1-5*03 (1) and IGKV1-39*01 (1). The sequences are in `/scratch/fast/ziv/AbAI/outputs/claude_code/apply_02_2026-09-24_1627/results_apply_02.csv`, with per-chain germline and CDR annotation in `lights_annotated.csv`; the heavy chain was passed through untouched.

## What I ran
- `execute_anarci_number` on the heavy -> is_antibody=True, chain_type H, IGHV3-48*03 / IGHJ2*01, 128 residues, quality GOOD, CDR-H3 21 aa. Took: the confirmation it is a complete VH, so nothing needed restoring before generation.
- `execute_run_lichen` (heavy=input, n=10, germline_seed=None, cdrs=None, filtering=None, IMGT) -> n_generated=10 but only 9 unique. Took: the 9 distinct light chains.
- `execute_run_lichen` again, identical settings -> 10 more, all unique. Took: the single first sequence not already in the pool, giving 10 distinct.
- `execute_anarci_number` on each of the 10 lights -> chain_type, V/J germline, CDRs. Took: all K, all GOOD, 10 distinct CDR-L3s, the four-germline breakdown above.

## Limits
- Nothing independently scored these pairings. Humatch `CNN_P` and the liability scan were dropped from the approved step list, so "could pair" rests on LICHEN's conditioning alone; no paired-humanness, developability or structural check was run.
- The ten are therefore unranked - no score existed to order them by. Do not read the file order as preference.
- Germline breadth is narrower than the count suggests: every chain is kappa, no lambda appeared, and the six IGKV3-15 lights share one framework, differing mainly in the CDR-L3 tail. Pass `germline_seed` if real V-gene spread is needed.
- LICHEN returned an exact duplicate within its first call, so the tenth chain comes from a second run. Expect to dedupe when requesting an exact N.
- No antigen was supplied and none was used. These are plausible pairing partners by sequence model, not predicted binders, and none is the antibody's true cognate light chain.
