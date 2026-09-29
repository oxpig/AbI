# recommend_17

## Answer
Use `execute_run_antifold` — it is the only inverse-folding tool here, redesigning sequence conditioned on the antibody's 3D structure. Point it at a PDB with `regions="CDR1 CDR2 CDR3"` to restrict redesign to the CDR loops. If you don't have a structure yet, produce one first with `execute_predict_structure`, then feed that PDB to AntiFold.

## Why
- `execute_run_antifold` — kept: structure-conditioned inverse folding, takes a `pdb_file` and a `regions` argument that targets CDRs directly.
- `execute_predict_structure` — kept as a prerequisite only; it builds the PDB, it does not redesign sequence.
- `execute_ablang2_score` / `execute_ablang_restore` — ruled out: language-model masking, sequence-only, no 3D constraint.
- `execute_run_lichen`, `execute_humatch_humanise` — ruled out: framework/humanization tools, they preserve CDRs rather than redesign them.
- `execute_run_paragraph`, `execute_run_scalop` — ruled out: structural annotation (paratope, CDR canonical form), not generative.

## Limits
- CDR redesign carries direct binding risk; per project guidance AntiFold on CDRs is not a routine step — cap at 1–2 mutations per CDR, treat CDR-H3 as a last resort, and re-check canonical form with `execute_run_scalop` before/after.
- Output is a hypothesis, not a final sequence: score every variant (e.g. `humatch_classify`, `run_tap`) before selection.
- Results depend on the input model's quality; a predicted structure propagates its own error into the redesign.
