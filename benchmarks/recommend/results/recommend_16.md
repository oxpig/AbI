# recommend_16

## Answer
Use `execute_run_lichen`. It is the default light-chain generator and is built exactly for this: given a heavy chain, it generates light chains co-optimized to pair with that heavy. Pass `heavy=<VH sequence>` and `n=<how many lights you want>`, optionally constraining the V-gene family with `germline_seed` (e.g. `["IGKV1"]`).

## Why
- `execute_run_lichen` — kept: purpose-built heavy→light generation, takes priority over p-IgGen; supports batching (`heavies=`), V-gene constraint, CDR fixing, and a bispecific common-light mode.
- `execute_run_piggen` — defensible fallback: heavy-only input generates a light, but it is a general paired-Ig language model, not a pairing-specific designer.
- `execute_lichen_score` — ruled out: scores existing VH/VL pairs, generates nothing (and does not separate cognate from cross-paired lights).
- `execute_run_antifold` / `execute_ablang2` — ruled out: redesign or restore residues in an existing light chain; they cannot create a light where none exists.

## Limits
- LICHEN lights are specific to the input heavy — do not transplant them onto a different heavy; that is cross-pairing.
- Run LICHEN calls sequentially, never as parallel operators; `cdrs=` and `filtering=` multiply runtime substantially.
- `filtering=['Humatch']` gates on the light alone and will not raise paired CNN_P — score with `humatch_classify` instead.
