## Answer

I built an unliganded Fv model of this pair with ImmuneBuilder/ABodyBuilder2 and wrote it to
`apply_10.pdb` (copy of `apply_10_fv.pdb` in the run directory) — 3549 atoms, chain H 124 residues,
chain L 108 residues, IMGT-numbered with CDR-H3 insertion codes 111A/112A/112B, so Paragraph,
SPACE2, AntiFold and ITsFlexible can read it as-is. Mean predicted error is 0.348 Å (ABodyBuilder2
writes per-residue RMSPE into the B-factor column), which is a confident model overall. The
sequences were folded exactly as supplied; nothing was mutated, trimmed or renumbered.

## What I ran

- `execute_anarci_number(sequence=<heavy>, chain_name="Heavy")` — pre-flight; took chain_type `H`,
  IGHV2-5*02 / IGHJ5*01 (human), sequence_quality GOOD.
- `execute_anarci_number(sequence=<light>, chain_name="Light")` — took chain_type `K`,
  IGKV1-5*01 / IGKJ1*01 (human), sequence_quality GOOD; confirms the pair is VH + Vkappa, not two
  chains of one type.
- `execute_predict_structure(heavy=..., light=..., output_name="apply_10_fv")` — took the PDB path
  and `mean_bfactor` = 0.348 Å. Deterministic; the tool exposes no temperature or seed.

## Limits

- The B-factor column is predicted error (RMSPE in Å), not a crystallographic B-factor. Any tool or
  script that reads it as a real B-factor, or as pLDDT where high = good, will invert the meaning.
- Confidence is not uniform. Every residue above 1 Å sits in CDR-H3 (H109-H113, peaking at 3.84 Å on
  VAL H111A) or CDR-L3 (L108-L109, L113-L114). CDR-H3 here is 16 residues (AHRQAPGVGLRLAFDS) — long
  loops are ABodyBuilder2's weakest region, so treat that loop's conformation as a hypothesis.
  Paratope or docking work that leans on CDR-H3 geometry should account for this.
- Fv only: no constant domains, no antigen, no glycans, no waters. The VH-VL orientation is the
  model's own prediction, unconstrained by any partner.
- A single deterministic model, so there is no conformational ensemble here — it says nothing about
  how mobile the loops actually are. `execute_run_itsflexible` on this PDB would answer that; I did
  not run it, as you asked only for the model.
