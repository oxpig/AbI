## Answer

Use `execute_run_paragraph` — it predicts the paratope from an Fv structure and returns the antigen-binding residues (probability ≥ 0.734). It needs an IMGT-numbered PDB with chains H/L, so if you only have sequences, run `execute_predict_structure(heavy=..., light=...)` first and feed the resulting PDB to Paragraph.

## Why

- `execute_run_paragraph` — kept: the only tool that directly predicts which residues contact antigen.
- `execute_predict_structure` — kept as a prerequisite, not the answer: it gives the PDB Paragraph needs, but reports no binding residues itself.
- `execute_run_scalop` / `execute_anarci_number` — ruled out: they delimit CDR loops by numbering/canonical form, which is not the same as the contacting subset (and misses framework contacts).
- `execute_run_itsflexible` — ruled out: scores loop flexibility, not binding.
- `execute_run_tap`, `execute_check_liabilities` — ruled out: developability, unrelated to the paratope.

## Limits

- Paragraph predicts the paratope from the unbound antibody alone; it does not use the antigen and cannot give the epitope or a specific antibody–antigen interface.
- Output quality depends on the input model — check the structure-prediction confidence before trusting residue-level calls.
- The 0.734 cutoff is a fixed threshold; residues just below it may still contact antigen.
