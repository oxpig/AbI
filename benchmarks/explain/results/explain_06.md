# explain_06 — CDR-H3 flexibility of ab_p.pdb

## Answer

CDR-H3 of `ab_p.pdb` is predicted to be **flexible**, and both available predictors agree. The loop predictor returns a flexibility score of **0.163**, which falls in ITsFlexible's high-confidence-flexible band (≥ 0.12), and the independent anchors predictor returns **0.795**, flexible against its own band table but with low confidence, sitting just under its 0.80 high-confidence edge. In practice this means the H3 loop is expected to sample several conformations in solution rather than sitting pre-organised in one rigid state — the binding site is likely to rearrange on antigen engagement instead of presenting a fixed shape.

## What I ran

- `execute_run_itsflexible` — `pdb_file=ab_p.pdb`, `chain="H"`, `resi_start=107`, `resi_end=116`, `predictor="loop"`, `ab_chains="HL"` → `flexibility_score = 0.16263403`, `call = "flexible"`, `call_confidence = "high"`.
- `execute_run_itsflexible` — same structure, `resi_start=105`, `resi_end=118`, `predictor="anchors"`, `ab_chains="HL"` → `flexibility_score = 0.79533273`, `call = "flexible"`, `call_confidence = "low"`.

The two scores are not comparable to each other numerically; each is read against its own FPR/FNR-calibrated band row, and the wrapper applied those bands to produce the calls above.

## Limits

- **The input is a predicted model, not an experimental structure.** `ab_p.pdb` is an ABodyBuilder2 model refined with OpenMM, so the prediction describes the modelled loop geometry. A crystal or cryo-EM structure could shift the call.
- **The anchors call is low confidence.** At 0.795 it is close enough to the 0.80 boundary that the second predictor should be treated as corroboration of direction, not as a second high-confidence vote. The high-confidence part of the answer rests on the loop predictor alone.
- **This is a binary conformational call, not an amplitude.** It does not tell you how far the loop moves, which alternative conformations it adopts, or which individual residues are the hinge.
- **It says nothing about affinity or developability.** Flexible H3 is not inherently good or bad — it can mean productive induced fit or an entropic penalty on binding. Deciding which requires binding data, not this output.
- **Do not use it to justify mutating H3.** The result flags conformational heterogeneity; it does not identify which positions are safe to change. Paratope residues would need `run_paragraph` first.
