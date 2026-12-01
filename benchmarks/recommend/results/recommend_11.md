## Answer

Use `execute_run_space2` — it clusters antibody structures by CDR-loop structural similarity, which is exactly "binding-site shape". Pass all 200 PDBs at once as `pdb_files`; they must be IMGT-numbered with chain IDs H and L. Keep `cutoff=1.25` Å for the standard grouping and set `n_jobs=-1` to use all cores.

## Why

- `execute_run_space2` — kept: purpose-built structural clustering of antibodies by CDR conformation; handles a whole batch in one call.
- `execute_run_scalop` — ruled out as primary: assigns canonical CDR forms from sequence, a coarse categorical label, not structural clustering; usable as a cheap sequence-only cross-check.
- `execute_run_paragraph` — ruled out: predicts which residues form the paratope for one structure; no grouping across models.
- `execute_run_kasearch` / `execute_run_itsflexible` — ruled out: repertoire similarity search and loop flexibility, neither groups by shape.

## Limits

- Default `length_tolerance="same_length_only"` compares only antibodies whose six CDRs all match in length, so length-variant models land in singleton clusters; relax it (per-CDR array, H1–H3 then L1–L3) to compare across lengths, and use `d_metric="dtw"` if you relax more than one CDR.
- Requires real IMGT-numbered PDB structures — predict them first if you only have sequences.
