# Answer

Use `execute_predict_structure` — it is the only structure-prediction tool in the toolkit (ImmuneBuilder-style Fv modelling, GPU, ~2.9 GB VRAM, ~14 s). Give it the paired `heavy` and `light` sequences plus an `output_name`; it returns a PDB of the Fv and a `mean_bfactor` (mean per-residue RMSPE in Å) as the confidence read. There is no defensible alternative for building the model itself.

# Why

- `execute_predict_structure` — kept: the sole sequence-to-PDB Fv predictor; single-pair or batch via `antibodies=[...]`.
- `execute_run_antifold` — ruled out: inverse folding, it *consumes* a PDB rather than producing one.
- `execute_run_paragraph` / `execute_run_itsflexible` — ruled out: downstream structure analysis (paratope, loop flexibility); they need a PDB as input.
- `execute_run_space2` — ruled out: clusters existing structural models, does not predict them.
- `execute_anarci_number` / `execute_run_scalop` — ruled out: numbering and CDR canonical-form assignment, sequence-level only.

# Limits

- No sequences were supplied with the request, so nothing was run — supply VH and VL to execute.
- Confidence check is on you: mean per-residue RMSPE > 1 Å flags likely-inaccurate regions, usually CDR-H3.
- GPU tool — check free VRAM before stacking it with other GPU jobs.
