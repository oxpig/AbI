# Answer

Over-generate with at least two orthogonal generators, then filter and cluster down to N. The workhorse is **`execute_run_lichen`** — generate n new light chains for the parental heavy (`germline_seed` to steer V-gene family, `cdrs` to hold the original CDRs) — paired with **`execute_ablang2_score`** in restore mode, varying the `mask_positions_heavy` / `mask_positions_light` sets to diversify the heavy. Screen the pool with `execute_run_tap` + `execute_check_liabilities` and pick the final set with `execute_run_space2`.

# Why

- `execute_run_lichen` — kept: the default light-chain generator, co-optimizes the light for the given heavy; run sequentially, never in parallel.
- `execute_ablang2_score` — kept: mask-and-restore diversifies the heavy; argmax, so diversity comes from varying the mask, not resampling.
- `execute_run_antifold` — kept as optional structure-guided CDR sampling when a PDB exists (`temperature`, `regions`).
- `execute_run_piggen` — ruled out as primary: LICHEN takes priority; its generated partner chain is de novo including CDRs.
- `execute_humatch_humanise` with different `target_gene_H/L` — kept as a framework-diversity lever, not a diversifier per se.
- `execute_lichen_score` — ruled out for cross-pair testing; it does not separate cognate from cross-paired lights.

# Limits

- LICHEN lights are specific to their input heavy — reusing them on other heavies is cross-pairing.
- Diversity must be gated on binding risk: unconstrained CDR sampling trades affinity for spread.
