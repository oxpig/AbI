# recommend_25

## Answer
No tool in this toolkit identifies antigen residues — there is no epitope predictor, no docking, and no antigen-complex modeller. The closest available function is `execute_run_paragraph`, which predicts the **paratope**: the antibody residues likely to contact antigen, from an antibody-only structure. If you want the antigen side, you need an antibody–antigen complex (experimental or docked/co-folded) and a contact calculation outside this toolkit.

## Why
- `execute_run_paragraph` — kept as the nearest alternative, but it returns antibody binding residues (paratope), not antigen residues (epitope).
- `execute_predict_structure` — ruled out: models the Fv alone, no antigen chain.
- `execute_run_itsflexible` / `execute_run_scalop` — ruled out: CDR flexibility and canonical form, nothing about contacts.
- `execute_run_space2` — ruled out: structural clustering of antibodies.
- `execute_run_kasearch` — ruled out: repertoire similarity search, no antigen information.

## Limits
- Paratope ≠ epitope: Paragraph gives you where the antibody binds, which only constrains the epitope indirectly.
- Paragraph needs an IMGT-numbered PDB with chains H/L; its `binding_residues` are thresholded at probability ≥ 0.734.
- If you already have a complex PDB, a plain heavy-atom distance cutoff (e.g. 4.5 Å) gives the epitope directly — no tool here required.
