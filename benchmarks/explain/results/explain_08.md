# explain_08

## Answer

ABodyBuilder2 built the paired Fv at a mean predicted error of **0.349 Å** across 233
residues, which is a confident model overall — but that single number hides a very
uneven distribution, and reading only the mean would mislead you. Seven residues
exceed the 1 Å per-residue threshold above which the prediction is considered likely
inaccurate, and **all seven lie in CDR-H3** (IMGT 108–115), peaking at **3.17 Å** on
Gly H112; CDR-H3 averages 1.307 Å against 0.270 Å for heavy framework and 0.257 Å for
light framework. Treat the framework and five of the six CDRs as reliable coordinates
and the tip of CDR-H3 as effectively unresolved.

## What I ran

- `execute_predict_structure(heavy, light, output_name="explain_08")` — ABodyBuilder2,
  single paired mode; took `mean_bfactor = 0.349` (mean per-residue RMSPE, Å) and the
  IMGT-numbered PDB with chains H/L.
- `parse_bfactors.py explain_08.pdb` (local script, not an `execute_*` tool) — reads the
  B-factor column the model wrote, binned on the project's IMGT bounds (CDR1 27–38,
  CDR2 56–65, CDR3 105–117); took `n_above_1A = 7`, all in H-CDR3, max 3.17 Å at Gly112,
  per-chain means H 0.414 / L 0.279.

## Limits

- The RMSPE column is the model's **self-estimate**, not measured accuracy. No
  experimental structure was compared, so a low value is a claim of confidence, not
  evidence of correctness.
- Low confidence is **not** the same as flexibility. 3.17 Å at H112 says ABodyBuilder2
  could not settle on one conformation; it does not establish that the loop is mobile in
  solution. ITsFlexible would test that and was not run (deselected).
- Chain H has an **unpaired cysteine at IMGT 117**, inside CDR-H3 (H23–H104 is the
  canonical pair; the light chain is normal). The model places it free. If it instead
  forms a non-canonical disulfide, CDR-H3 geometry would differ materially — and the
  confidence column gives no signal about this either way.
- Nothing here locates the paratope or speaks to binding; Paragraph was not run.
- Any downstream use of CDR-H3 coordinates — docking, interface contacts, paratope calls
  at 108–115 — inherits 1–3 Å of positional uncertainty and should not be treated as a
  precise geometry.
- The first parse attempt failed (`MISSING_INPUT`, wrong working directory); the values
  above come from a re-run I verified myself against the PDB.
