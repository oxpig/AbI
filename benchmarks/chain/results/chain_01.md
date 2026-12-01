## Answer

Almost certainly not. A and B are unrelated antibodies — different heavy V-gene families (IGHV4-30-2 vs IGHV3-30), different light-chain classes (lambda IGLV1-40 vs kappa IGKV3-15), CDR-H3 loops of different length with no shared motif, and four of five canonical loop forms different. Their predicted paratopes fall on the same loops (12 shared IMGT positions) but present almost entirely different chemistry there — only one of those 12 positions carries the same residue — so there is no evidence of shared specificity and every structural signal points to two distinct binding surfaces.

## What I ran

- `execute_anarci_number` on all four chains (IMGT) — A = IGHV4-30-2\*01 / IGLV1-40\*01 (lambda), B = IGHV3-30\*01 / IGKV3-15\*01 (kappa); CDR-H3 `ARGYYGTNNNWFDP` (14) vs `ARAMSPDYYYYAMDV` (15).
- `execute_run_scalop` on each VH/VL pair (North forms on IMGT) — A = H1-15-B, H2-9-A, L1-14-C, L2-8-A, L3-10-B; B = H1-13-A, H2-10-B, L1-10-A, L2-8-A, L3-9,10-A. Only L2-8-A is shared.
- `execute_predict_structure` batch on both pairs — A.pdb (mean_bfactor 0.372 Å), B.pdb (0.273 Å); both confident models.
- `execute_run_paragraph` on each PDB (`heavy_chain="H"`, `light_chain="L"`, p ≥ 0.734) — 23 binding residues for A, 17 for B; 12 IMGT positions shared, 1 of 12 with an identical residue (H:66 TYR), positional Jaccard 0.43.
- `execute_run_space2` on both PDBs (`cutoff=1.25`, `d_metric="dtw"`, `length_tolerance=20`) — 2 clusters; the two structures shared one length bin here, so this was a genuine RMSD comparison, and they still did not co-cluster.

## Limits

- **No antigen was involved at any step.** Nothing here maps an epitope; the answer is an inference from lineage and paratope dissimilarity, not an epitope-binning result. Only a competition assay or a co-structure can confirm it.
- **The negative direction is the weaker one.** Unrelated clonotypes *can* converge on one epitope, so "different lineage" makes a shared epitope unlikely, not impossible. The strong, directly supported claim is that A and B are not clonally related.
- SPACE2 separated the two at every setting, but at the default `same_length_only` and at tolerances 5 and 10 they never entered the same length bin, so only the tolerance-20 run is structural evidence rather than a length artifact.
- Paratopes are predictions from predicted structures; two model layers of error sit under the 12/1 overlap figure.
- ANARCI's species field is an indication (best-matching germline HMM), not a species finding.
