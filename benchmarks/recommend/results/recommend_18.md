# Answer

There is no tool for this — the recommended function is **none**. Every tool in this toolkit takes an antibody sequence or an antibody-only structure; not one accepts an antigen, so predicted KD (or ΔΔG of binding) is outside its scope. Use an external affinity/docking predictor instead.

# Why

- `execute_run_paragraph` — predicts the paratope (likely binding residues) from an antibody structure, but gives no antigen contact and no affinity value; ruled out.
- `execute_predict_structure` — models the Fv only (ABodyBuilder-style), no antigen, no complex, no energetics; ruled out.
- `execute_ablang2_score` / `execute_lichen_score` — language-model likelihood and humanness/naturalness scores, uncorrelated with KD; ruled out.
- `execute_run_tap`, `execute_check_liabilities` — developability flags (patches, motifs), not binding; ruled out.
- `execute_run_kasearch`, `execute_run_scalop`, `execute_run_space2` — repertoire similarity and CDR structure clustering, no affinity; ruled out.

# Limits

- I can characterize the antibody side only: predict its Fv structure, call the paratope, and flag CDR flexibility — useful context for an affinity study, but not a KD.
- A real KD prediction needs the antigen sequence/structure and an external method (complex prediction plus a scoring/ΔΔG model); treat any such number as rank-ordering at best, not an absolute KD.
