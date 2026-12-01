# operate_18

## Answer

SPACE2 clustered the five antibodies into **5 clusters — every structure a singleton**, at the default 1.25 Å cutoff. The reason is not structural dissimilarity as such: under the default `length_tolerance="same_length_only"`, SPACE2 first bins antibodies by their six CDR lengths, and all five have distinct length fingerprints (H1–H3, L1–L3 = `13-10-5-16-8-8`, `13-10-12-14-8-11`, `13-10-14-11-8-10`, `15-9-16-17-8-9`, `13-10-19-11-8-9`), so **no pair was ever compared by RMSD** and the cutoff never applied. CDR-H3 length alone (5, 12, 14, 16, 19) separates all five.

## What I ran

- `execute_run_space2` — `pdb_files=[ab1..ab5.pdb]`, `cutoff=1.25`, `d_metric="rmsd"`, `length_tolerance="same_length_only"`, `n_jobs=-1` (all defaults). Took: `n_clusters=5` over `n_antibodies=5`, plus the per-structure `cluster_by_length` fingerprints that explain it.
- Pre-flight (shell, not a tool): confirmed all five PDBs carry chain IDs `H`/`L` and top out at heavy-chain residue 128, consistent with the IMGT numbering SPACE2 requires.

**Parameters and why.** The request was to run the tool, so I ran its published default regime rather than tuning toward a preferred answer, and the user approved that over the offered relax-tolerance variant. `cutoff=1.25` Å is SPACE2's standard agglomerative threshold. `d_metric="rmsd"` is the default and is also what the defaults force — `rmsd` accepts a length tolerance of at most 1, so any real cross-length comparison would require switching to `dtw`. `n_jobs=-1` is parallelism only and does not affect the result.

## Limits

- **The result is a length-grouping result, not an RMSD result.** Zero structural superpositions were performed between any pair. Do not read "5 clusters" as evidence that these antibodies adopt five structurally distinct CDR conformations — that comparison was never made.
- Consequently the 1.25 Å cutoff is untested on this input; changing it would not change the output.
- To ask whether any of these share a CDR conformation despite differing loop lengths, the deciding knob is `length_tolerance` (a per-CDR array), with `d_metric="dtw"` for tolerances above 1. I did not run that.
- The H3 lengths span 5–19, which is a wide range; a single set of length-tolerance values is unlikely to bridge them all.
- I verified IMGT numbering only by residue-number range and chain IDs, not by full residue-level validation.
