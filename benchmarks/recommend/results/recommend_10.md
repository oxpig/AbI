## Answer

Use `execute_run_itsflexible` — it is the dedicated CDR/loop conformational-flexibility classifier, and its defaults (`chain="H"`, `resi_start=107`, `resi_end=116`, `predictor="loop"`) already target CDR-H3 in IMGT numbering. It returns a `flexibility_score` (0–1, higher = more flexible) plus a calibrated `call` of "flexible" / "rigid" / "ambiguous" — read `call`, not the raw number. It needs an IMGT-numbered PDB, so run `execute_predict_structure` first if you only have sequence.

## Why

- `execute_run_itsflexible` — kept: purpose-built flexibility predictor with per-predictor calibrated bands; CDR-H3 is its default window.
- `execute_predict_structure` — kept as a prerequisite only: supplies the IMGT-numbered PDB, says nothing about flexibility itself.
- `execute_run_scalop` — ruled out: assigns canonical loop forms, and H3 has no canonical class; it is not a flexibility measure.
- `execute_run_paragraph` — ruled out: predicts paratope residues, a different structural question.
- `execute_run_space2` — ruled out: clusters antibodies by CDR shape across a set, not single-loop flexibility.

## Limits

- Prediction is from a single model; a modelled (not crystal) H3 adds uncertainty on top.
- Scores are only interpretable against the bands for the `predictor` used — don't compare `loop` to `anchors` scores.
- For `predictor="anchors"`, use bounds 105–118 instead.
