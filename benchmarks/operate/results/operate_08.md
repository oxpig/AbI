# operate_08

## Answer

Hu-mAb scores the heavy chain at **0.0000 against all seven human heavy V-gene models (hv1–hv7)**, every one below its gene-specific threshold, so `is_human = false` — the chain is classified as non-human by every model, consistent with a murine framework. The reported `best_vgene` is `hv5` with `best_score = 0.0` and `best_margin = -0.52`; that gene wins only because it carries the lowest threshold (0.52), not because it scored higher than the others. A positive control run through the identical path (adalimumab VH, a fully human antibody) returned hv3 = 0.995 with `is_human = true`, confirming the zeros are a real measurement rather than a model-loading failure.

## What I ran

- `execute_run_humab(heavy=<query>, score_only=True)` — **failed**, `MISSING_INPUT`: `Hu-mAb models directory not found at /scratch/fast/ziv/AbAI/sabbox_local/data/humab_models`. Took from it only the missing path.
- `execute_run_humab(heavy=<query>, name="operate_08_query", score_only=True, vgene_h=None, threshold_h=None, light=None)` — after symlinking `sabbox_local`. Took: all seven hv scores = 0.0000, `is_human = false`.
- `execute_run_humab(heavy=<adalimumab VH>, name="control_adalimumab", score_only=True)` — positive control, same parameters. Took: `best_vgene = hv3`, `best_score = 0.995`, `is_human = true`.

## Limits

- The tool is Hu-mAb (Marks et al. 2021): per-V-gene Random-Forest humanness classifiers. A chain counts as human if *any* V-gene score clears that gene's threshold. It measures framework humanness only — it says nothing about affinity, developability, or actual clinical immunogenicity.
- `best_vgene = hv5` is a threshold artifact at a zero score and must not be read as the closest human V-gene family. Use ANARCI or Humatch for germline assignment.
- A score of 0.0 is a floor, not a graded distance from human — it cannot rank how far from human the chain is, nor which residues to change.
- The project reference treats Humatch as the humanness prior and Hu-mAb as the complementary second signal; only Hu-mAb was run here, so this is a one-sided read.
- This checkout lacked `sabbox_local/`; I created a symlink to `/scratch/fast/ziv/ABagent/sabbox_local` (already gitignored). Without it the tool cannot run.
- Light chain was not supplied, so this is a heavy-chain-only verdict.
