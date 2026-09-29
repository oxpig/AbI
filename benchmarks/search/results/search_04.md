# search_04

## Answer

No — neither chain has an exact or near-exact counterpart in the OAS mirrors searched. The best whole-domain hit for the heavy chain is only 82.9% identical and its CDR-H3 (`AKDSVPRDNYLYHMDV`) has no exact match anywhere (best CDR3 hit 81.3%, a shorter `AKDSVPRDYYYGMDV`); the kappa chain is much more repertoire-typical at 92.5% whole-domain and 88.9% CDR-L3, but that is ordinary IGKV1-33/IGKJ5 background, not a specific prior observation. On this evidence the pairing is unseen, and the heavy chain in particular looks engineered rather than repertoire-derived.

## What I ran

- `execute_anarci_number` on both chains — heavy = human IGHV3-30-3\*02 / IGHJ6\*01 at only **0.837** V-gene identity (an unusually mutated framework); light = human kappa IGKV1-33\*01 / IGKJ5\*01 at 0.913. Both `sequence_quality: GOOD`.
- `execute_run_kasearch` — Heavy, `regions=["whole","cdr3"]`, `length_matched=[False,False]`, `keep_best_n=10`, `oasdb_tiny_20230111` (10M, human heavy only). Took: top `Identity` **0.8293**.
- `execute_run_kasearch` — Light, `species="Human"`, `regions=["whole","cdr3"]`, `keep_best_n=10`, `oasdb_small_20230111` (86M, the only mirror with light chains). Took: top `Identity` **0.9252**.
- `execute_run_kasearch` — Heavy, `species="Human"`, `regions=["whole"]`, `oasdb_small_20230111`. Took: top `Identity` **0.8293** (unchanged by the 8.6× larger database).
- `execute_run_kasearch` — Heavy, `species="Human"`, `regions=["cdr3"]`, `oasdb_small_20230111`. Took: top `Identity` **0.8125**.
- `execute_run_kasearch` — Light, `species="Human"`, `regions=["cdr3"]`, `oasdb_small_20230111`. Took: top `Identity` **0.8889**.

## Limits

- OAS is **B-cell repertoire sequencing only**. Absence here says nothing about Thera-SAbDab, patent literature, or the PDB — a known therapeutic would not necessarily appear. "Not in OAS" is not "novel".
- The two chains were searched **independently** (OAS unpaired mirrors), so nothing here supports or refutes this specific VH/VL pairing.
- The largest mirror (2.4B) was not searched; results come from the 10M and 86M subsets. Identity ceilings could rise slightly on the full set, but going 10M → 86M moved the heavy top hit by 0.0000, so headroom looks small.
- The combined-`regions` calls returned a single flat whole-domain `Identity` per hit, which is why the CDR3 numbers come from separate dedicated runs.
- Low heavy identity is driven by framework as much as CDR3 — ANARCI puts the heavy framework 16% away from its own germline, so this is consistent with an engineered/humanized construct whose framework is deliberately non-repertoire.
