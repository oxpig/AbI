# Answer

The two are measuring different things, so there is no contradiction: `execute_check_liabilities` scans the linear sequence for chemical motifs (NG/DG deamidation, NxS/T glycosylation, M/W oxidation), while PSH is a structure-derived score for hydrophobic side chains clustering in 3D on the Fv surface. A clean liability scan therefore does not clear an amber PSH — you have a spatial aggregation-propensity flag, not a chemical-degradation one. I would re-read the `execute_run_tap` output's per-CDR `Patch_Hydrophob_CDR` breakdown to localise which CDR carries the patch, sanity-check the model it was computed on, then fix framework/patch-periphery first and touch CDR residues only as a last resort, re-running TAP after each single change.

# Why

- `execute_run_tap` — kept: its per-CDR hydrophobic-patch breakdown is what localises the PSH offender.
- `execute_predict_structure` — kept as a check: PSH comes from a predicted Fv, so a poor `mean_bfactor` can produce a spurious amber.
- `execute_check_liabilities` / `execute_suggest_liability_fixes` — ruled out as the fix path: no motif is flagged, so there is nothing for them to act on.
- `execute_run_antifold` — kept in reserve: proposes tolerated substitutions at the patch if framework edits are not enough.

# Limits

- Amber is a caution band, not a fail; accepting it can be correct if the patch residues are paratope.
- Hydrophobic CDR residues are frequently binding hotspots — any PSH fix needs a binding-risk screen.
