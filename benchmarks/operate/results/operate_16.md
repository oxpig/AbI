## Answer

`predict_structure` ran successfully on the supplied VH/VL pair and wrote a paired-Fv model to `operate_16.pdb` (284,274 bytes) in the run directory. The model's `mean_bfactor` is **0.3 Å** — this field is mean per-residue RMSPE, a predicted-error estimate where lower is better and per-residue values above 1 Å flag likely-inaccurate regions, so 0.3 Å indicates a confident model overall. The only parameters this tool exposes are the two chain sequences, an optional output name, and an optional batch list; it has no temperature, seed, or region controls, so there was no scientific tuning to do.

## What I ran

- `execute_predict_structure` — single-pair mode with `heavy=<VH>`, `light=<VL>`, `output_name="operate_16"`; batch `antibodies` argument left unset. Took `mean_bfactor = 0.3` and the PDB path `operate_16.pdb`.

## Limits

- **0.3 Å is a whole-model mean, not a per-region verdict.** CDR loops — especially CDR-H3 — routinely carry higher local error than the framework they are averaged with. Before trusting any loop conformation, read the per-residue B-factor column in the PDB and apply the >1 Å threshold there, rather than relying on the aggregate.
- **RMSPE is the model's self-assessment,** a predicted error against an unseen truth, not a measurement against a solved structure. It reports internal confidence and can be confidently wrong.
- **This is an unbound Fv model with no antigen.** It says nothing about binding, epitope, or the conformation the CDRs adopt on complex formation, and the elbow angle between VH and VL is among the less reliable features of any predicted Fv.
- **No downstream analysis was run.** Paratope identification (`run_paragraph`), CDR-loop flexibility, and developability (`run_tap`) were outside what was asked; none of those numbers exist for this antibody yet, and I have not estimated them.
- **The sequences were not independently validated.** I did not run `anarci_number` to confirm chain types, numbering, or that either chain is complete, so the model rests on the input being the intact VH/VL pair it appears to be.
