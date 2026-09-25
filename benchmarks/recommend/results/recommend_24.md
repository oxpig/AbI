# Answer

Trust it as a weak negative signal, not a pass. `execute_run_tap` green only means the metric fell inside the clinical-stage therapeutic distribution (Raybould 2019) — and four of the five metrics (PSH, PPC, PNC, SFvCSP) are computed on an ABodyBuilder2 *predicted* structure, so they inherit model error, worst in CDR-H3. Only L (total CDR length) is sequence-derived and near-deterministic; check how far the numeric value sits from the amber boundary and pair the result with a liability scan before calling developability clean.

# Why

- `execute_run_tap` — the source of the flag; kept, but read the numeric value and its margin, not just the colour.
- `execute_predict_structure` — kept as a corroborator: `mean_bfactor` / per-residue RMSPE > 1 Å over the CDR loops means the structural TAP metrics rest on an unreliable model.
- `execute_check_liabilities` — kept; TAP does not see deamidation, oxidation, glycosylation or isomerization motifs, so green TAP alone is not "developable".
- `execute_run_paragraph`, `execute_run_scalop` — ruled out; paratope and canonical-form calls say nothing about whether a TAP flag is real.

# Limits

- TAP is silent on expression, thermostability, viscosity at high concentration, and polyspecificity.
- A green flag near the amber boundary can flip on a single mutation — re-score after every edit.
