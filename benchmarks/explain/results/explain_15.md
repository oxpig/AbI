# explain_15

## Answer

SPACE2 returned five clusters for five structures — every antibody is a singleton, so no two of these binding sites share a shape. The separation is driven entirely by CDR length: each structure carries a unique six-CDR length vector, so the default same-length gate placed each one in its own length group and no pair was ever compared by RMSD. Read as a panel, this is maximal binding-site diversity with zero redundancy — there is no pair here you could drop as a near-duplicate.

## What I ran

- `execute_run_space2` — the five `set_0*.pdb` files, `cutoff=1.25`, `d_metric="rmsd"`, `length_tolerance="same_length_only"` (default), `n_jobs=-1` → `n_clusters=5` for `n_antibodies=5`, with each structure's `cluster_by_rmsd` equal to its own filename and all five `cluster_by_length` vectors distinct.

## Limits

- **The 1.25 Å RMSD cutoff was never exercised.** Because no two structures shared a length vector, SPACE2 performed zero pairwise RMSD comparisons. The five singletons are a length result, not a shape-distance result — this run gives no evidence about *how far apart* any two paratopes actually are in Å.
- **"Different shape" is not "different target."** SPACE2 clusters unbound CDR loop geometry. Antibodies with unrelated loop conformations can still bind the same antigen, even the same epitope. Nothing here speaks to specificity, affinity, or epitope binning.
- **The gate is relaxable, and the result may not survive it.** `length_tolerance` can be loosened to compare across lengths (`d_metric="dtw"` is required beyond a tolerance of 1). The user chose not to run that check, so the possibility that some pair is geometrically similar despite differing loop lengths remains open and untested.
- **CDR lengths are SPACE2's own definition.** The `cluster_by_length` vectors (e.g. `13_10_5_16_8_8` for `set_01`, ordered H1-H3 then L1-L3) use SPACE2's internal CDR bounds, which are wider than strict IMGT CDRs; do not compare these numbers against IMGT-derived CDR lengths directly.
- **Five is a very small panel.** Cluster counts on n=5 carry no statistical weight; this is a description of these five structures, not an estimate of diversity in any larger set they came from.
