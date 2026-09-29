# operate_19

## Answer

ITsFlexible classifies the CDR-H3 loop of `ab1.pdb` as **rigid with high confidence**, returning a flexibility score of **0.0087** on a 0–1 scale where higher means more flexible (multi-conformer). That score sits well inside the `loop` predictor's high-confidence rigid band (0–0.02), so this loop is predicted to adopt a single dominant conformation rather than interconverting between several.

## What I ran

- `execute_run_itsflexible` — `pdb_file="ab1.pdb"`, `chain="H"`, `predictor="loop"`, `resi_start=107`, `resi_end=116`, `ab_chains="HL"` → `flexibility_score=0.008670311`, `call="rigid"`, `call_confidence="high"`.

Parameter rationale: `chain="H"` with the tool's default `107–116` bounds targets CDR-H3, the loop that dominates paratope conformational variability and the tool's default subject. `ab_chains="HL"` tells the predictor to read the structure as a paired Fv, so the loop is evaluated in its real VH–VL context instead of as an isolated chain. `predictor="loop"` scores similarity across the loop residues themselves; its score was read against the `loop` row of the FPR/FNR-calibrated bands (Spoendlin et al. 2025), since each predictor has its own thresholds and the bands are not interchangeable.

Pre-flight inspection of the PDB (chain IDs, IMGT residue numbers, insertion codes, model count) was done with shell text processing, not a tool call, and produced no number used in the answer.

## Limits

- **The loop window is thin for this structure.** Chain H runs 104, 105, 106, 107 then jumps to 116 — no insertion codes — so CDR-H3 is IMGT-short and the default `107–116` window covers only two residues that are actually present. The score is therefore computed over a much smaller loop than the default bounds imply, and should be weighted accordingly.
- **No independent corroboration.** The `anchors` predictor (flanking Fv residues, `105–118`) was dropped from the plan at your request, so this is a single-predictor read with nothing to cross-check the thin-window concern above.
- **The input is a model, not an experimental structure.** The PDB header records AbodyBuilder2 prediction refined with OpenMM; flexibility inferred from a predicted backbone inherits that model's error.
- **Scope is CDR-H3 only.** The other five CDRs and the light chain were not scored, so this says nothing about overall paratope flexibility.
