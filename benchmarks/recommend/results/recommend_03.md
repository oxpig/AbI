# recommend_03

## Answer
Use `execute_humatch_humanise`. It rewrites framework residues toward a human V-gene while leaving the CDRs untouched, which is exactly the "humanize but keep the CDRs" case. Score first with `execute_humatch_classify` to get the starting CNN_H/CNN_L/CNN_P and the top V-genes, then humanize and re-score to confirm the gain.

## Why
- `execute_humatch_humanise` — kept: CDR-preserving framework humanization; `target_gene_H`/`target_gene_L` steer the human germline family.
- `execute_run_humab(score_only=False)` — defensible alternative: also framework-only, RF-based per V-gene, but slower and treated as the second signal after Humatch.
- `execute_humatch_classify` / `execute_run_humab(score_only=True)` — score humanness only; they measure, they do not mutate.
- `execute_run_lichen` — ruled out: generates new light chains for a given heavy, not a humanization of the existing pair.
- `execute_run_antifold`, `execute_run_piggen`, `execute_ablang_restore` — ruled out: structure/LM-based redesign or infilling, no human-germline objective.

## Limits
- Humanization is framework-only, but framework changes can still perturb Vernier/interface residues — check binding-relevant positions afterwards.
- Humanness is one objective; re-run TAP and liability checks on the humanized pair before treating it as final.
