# explain_14 — Paratope prediction for ab_r.pdb

## Answer
Paragraph predicts a 14-residue paratope out of the 73 CDR-vicinity residues it scores, split 10 on the heavy chain (IMGT H36; H57, H59, H62, H64; H109, H110, H111, H112, H112A) and 4 on the light (L38; L107, L108, L113) — every called residue sits inside an IMGT CDR, with the heavy CDR3 tyrosine run H110/H111/H112A the strongest signal at p = 0.985/0.985/0.978. The prediction is confident at its core and soft at its edge: 7 of the 14 calls are at p ≥ 0.9, but the weakest call, H57, is p = 0.738 against a 0.734 threshold, and H37 (p = 0.729) misses the cut by 0.005. Read the high-probability CDR-H3 and CDR-H2 cluster as solid and treat the boundary residues as a judgement call rather than a result.

## What I ran
- `execute_run_paragraph` — `pdb_file=assets/ab_r.pdb`, `heavy_chain="H"`, `light_chain="L"`, default call threshold 0.734; took the 14 `binding_residues` and their per-residue probabilities (max 0.985, median 0.907, min 0.738) out of 73 residues scored.

## Limits
- **These are probabilities, not contacts.** Paragraph scores each residue's propensity to bind; it does not say which ones contact a given antigen, how much buried surface each contributes, or what the affinity is. No antigen is present in the file.
- **The 0.734 threshold does real work here.** Nine residues score between 0.5 and 0.734, and H37 at 0.729 is separated from the called set only by the cutoff. The paratope's size and exact edge would shift with a different threshold; the top ~8 residues would not.
- **The input is an ABodyBuilder2 model, not an experimental structure.** Paragraph reads backbone geometry, so any CDR-loop modelling error — CDR-H3 most of all, which is where the strongest calls are — propagates into the prediction. I did not assess this model's per-residue accuracy.
- **Unliganded prediction.** It reflects the free-Fv conformation; induced fit on antigen binding is not modelled.
