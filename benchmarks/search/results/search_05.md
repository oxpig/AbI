# search_05 — framework or CDRs?

## Answer
The **framework** is the unusual part, and specifically the heavy-chain framework. Its CDRs are ordinary — CDR-H1 matches the best OAS hit exactly, CDR-H2 (`ISGRGDNT`) is found verbatim in an OAS repertoire sequence, CDR-H3 is a typical length 14, and all five SCALOP-assignable loops take standard canonical forms — yet the best whole-chain identity in 10M human heavy chains is only 83.6%, because 10 of the 14 differences from IGHV3-23 germline sit in framework, including a proline immediately before and a valine immediately after the invariant Cys23, plus Q13L. The light chain is unremarkable throughout.

## What I ran
- `execute_anarci_number` (heavy, light) → H = IGHV3-23*02 at 86.7% V-identity, IGHJ5*01; L = IGLV3-21*02 at 94.5%, lambda; both `is_antibody`, quality GOOD.
- `execute_run_kasearch` heavy, `oasdb_tiny` (Human/Heavy, 10M), `regions=["whole"]`, `length_matched=False`, `keep_best_n=10` → best Identity **0.836**, all top hits IGHV3-23.
- `execute_run_kasearch` heavy, same DB, `regions=["cdrs"]` → best Identity 0.667; one hit carries CDR-H2 `ISGRGDNT` exactly.
- `execute_run_kasearch` heavy, same DB, `regions=["cdr3"]`, `length_matched=True` → best Identity 0.571.
- `execute_run_kasearch` light, `oasdb_small` (`chain="Light"`, `species="Human"`), `regions=["whole"]` → best Identity **0.917**, all IGLV3-21*02.
- `execute_run_kasearch` light, same DB, `regions=["cdrs"]` → best Identity 0.857.
- `execute_run_scalop` (VH/VL) → H1-13-A, H2-10-B, L1-11-B, L2-8-A, L3-10,11-A — all standard canonical forms.
- `execute_humatch_classify` → cnn_h 1.0, cnn_l 1.0, cnn_p 0.999 (human-class, so the framework is odd within human, not non-human).

Positional counts I computed from the returned hit records (30 heavy hits): residue before the invariant Cys is S in 29/30 (query: P); position 13 is Q in 28/30 (query: L); residue after the Cys is A in 27/30 (query: V).

## Limits
- The heavy DB is the 10M-sequence human-heavy-only mirror; the light chain had to be searched against `oasdb_small`, so the two identities are not directly comparable.
- The positional frequencies come from 30 nearest-neighbour hits, not an unbiased repertoire sample — treat them as indicative.
- This says nothing about *why* the framework diverges (engineered vs somatic hypermutation), nor about binding, stability, or expression. CDR-H3 has no SCALOP canonical form by definition, so "CDRs are ordinary" is weakest for H3.
