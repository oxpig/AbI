## Answer

These five do not partition into epitope groups on this evidence: they are five distinct clonotypes (five different heavy/light V-gene pairings, CDR-H3 lengths 5/12/14/16/19, one lambda among four kappa), and no pair reaches SPACE2's calibrated 1.25 Å same-epitope threshold. The loosest defensible reading is one neighbourhood — set_02, set_03, set_05 — merging only at 2.5–3.0 Å, with set_01 and set_04 isolated. Since that sits 2–2.4× above the calibrated threshold and paratope chemistry contradicts it, I treat even that grouping as unsupported.

## What I ran

- `execute_anarci_number` on all 10 chains — all `is_antibody=True`, quality GOOD, human. Took the CDR lengths and V-genes: IGHV3-48/IGKV2-30, IGHV3-74/IGLV2-23, IGHV1-69/IGKV3-15, IGHV4-39/IGKV4-1, IGHV3-48/IGKV1-9. No two share all six CDR lengths.
- `execute_run_space2`, `length_tolerance="same_length_only"`, `d_metric="rmsd"`, `cutoff=1.25` — 5 singleton clusters, which the CDR lengths above made inevitable rather than informative.
- `execute_run_space2`, `d_metric="dtw"`, `length_tolerance=np.array([8,8,30,16,4,8])`, `cutoff=1.25` — still 5 singletons even with set_02/03/05 forced into one length bin. Took: no pair within 1.25 Å.
- `execute_run_space2` cutoff sweep 1.25→8.0 Å, same dtw settings — took the merge order: set_02+set_03 at 2.5 Å, set_05 joins at 3.0 Å, set_01+set_04 only at 5.0 Å.
- `execute_run_paragraph` on each PDB, `heavy_chain="H"`, `light_chain="L"`, threshold 0.734 — 14–22 paratope residues each. Took pairwise IMGT-position Jaccard (0.20–0.375, highest set_03|set_04) and paratope chemistry distance (closest set_01|set_05 at 0.115; set_02|set_03 near-farthest at 0.290).
- `execute_run_scalop` on each VH/VL — took canonical-form agreement over H1/H2/L1/L2/L3: set_03|set_05 4/5, set_04 unique at both H1 (H1-15-C) and H2 (H2-9-A).

## Limits

- No antigen is present in any file. Nothing here measures an epitope; every grouping is a CDR-structure and paratope proxy for it.
- The four signals nominate four different closest pairs (SPACE2 02–03, Jaccard 03–04, chemistry 01–05, canonical forms 03–05). They do not corroborate each other, which is why the verdict is "no supported grouping" rather than a ranked partition.
- SPACE2's `length_tolerance` bins before comparing, so set_01/set_04 and set_02/03/05 fell in separate bins: cross-bin pairs were never distance-compared at all, and their "never merges" entries are absence of comparison, not measured dissimilarity.
- All five are ABodyBuilder2 models, so CDR-H3 loop coordinates — the dominant specificity determinant and the longest loop here — are predictions carrying the most model error.
- Paratope Jaccard has an inflated floor: any two antibodies share scaffold IMGT positions, so only the relative ranking is usable, not the absolute values.
