# search_01 — Is the light chain unusual?

## Answer
No — the light chain is an ordinary, near-germline human kappa chain (IGKV2-30*01, 98.97% V-gene identity; IGKJ1*01), and OAS contains natural human repertoire sequences that match it at 99.12% across the whole chain and at 100% identity over its CDRs, including exact copies of its CDR-L3 `MQGTHWPPPT` in unrelated donors. All three light CDRs also take the most common canonical class (L1-16,17-A, L2-8-A, L3-9,10-A), so nothing about its loop structure is atypical either. The unusual chain in this pair is the heavy one: on the same database its best whole-chain neighbour is only 93.65%, with a long, distinctive 19-residue CDR-H3.

## What I ran
- `execute_anarci_number` (Light) — chain_type K, species indication human; V-gene **IGKV2-30*01 at 0.9897**, J IGKJ1*01; CDR-L3 `MQGTHWPPPT`.
- `execute_anarci_number` (Heavy) — chain_type H, IGHV3-48*03 (0.9898), CDR-H3 19 aa; used only as context.
- `execute_run_scalop` (Light) — canonical forms **L1-16,17-A / L2-8-A / L3-9,10-A** (all the common "A" class).
- `execute_run_kasearch` — Light, `regions=["whole"]`, `species="Human"`, `length_matched=[False]`, `keep_best_n=10`, db `oasdb_small_20230111` → **best identity 0.9912** (all 10 hits 0.9912, IGKV2-30*02).
- `execute_run_kasearch` — Light, `regions=["cdrs"]`, same settings → **best identity 1.0000** (all 10 hits 1.0000).
- `execute_run_kasearch` — Light, `regions=["cdr3"]`, `length_matched=[True]` → **best identity 1.0000**; hits carry the exact CDR-L3 `MQGTHWPPPT`.
- `execute_run_kasearch` — Heavy, `regions=["whole"]`, db `oasdb_tiny_20230111` → **best identity 0.9365**.
- `execute_run_kasearch` — Heavy, `regions=["whole"]`, db `oasdb_small_20230111` (re-run on the same DB as the light searches, for a fair contrast) → **best identity 0.9365**.

## Limits
- The light chain had to be searched against `oasdb_small_20230111` (86M seqs); the default `tiny` DB is human-heavy-only and asserts on `chain="Light"`. This is a subset of OAS, not the full 2.4B-sequence database — identities are lower bounds on the best possible match.
- KA-Search returns the top-N nearest neighbours, not frequency counts, so "common" here means "close matches exist in many unrelated donors", not a measured prevalence.
- OAS unpaired data was searched, so nothing here speaks to whether this **VH/VL pairing** is unusual — only the light chain in isolation.
- Species was restricted to Human; a non-human origin was not tested against.
- Typicality is not developability: this says nothing about liabilities, aggregation, or expression.
