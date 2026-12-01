# operate_14

## Answer

LICHEN generated 10 partner light chains for the supplied heavy chain, returning `n_generated=10` against `n_requested=10` with `success=true` in a single unconstrained call (~24 s wall time by the operator status timestamps). LICHEN is a conditional generative model for the *light* chain: given a VH, it designs VL sequences predicted to pair with that specific heavy, framework and CDRs together. I ran it at its defaults — no V-gene seed, no filtering, no CDR scaffolding — because the request named no constraint, and defaults show the model's native, unbiased output.

## What I ran

- `execute_run_lichen` — `heavy=<supplied VH>`, `n=10`, `germline_seed=None`, `filtering=None`, `cdrs=None`, `numbering_scheme="IMGT"`, `cpu=False`. Took: the 10 generated light-chain sequences and the `n_generated=10` count. Full dict saved to `lichen_raw.json` in the run directory.

Run directory: `/scratch/fast/ziv/AbAI/outputs/claude_code/operate_14_2026-09-24_1230`

## Limits

- **The generated lights are unvalidated.** The plan included an ANARCI check on one output light, but that step was deselected, so nothing numbered, chain-typed, or germline-assigned these sequences. By eye they carry kappa-like hallmarks (`DIQMTQ`/`DIVMTQ` starts, `FG..GT..` J-motifs), but that is my inspection, not a tool result — treat the chain type as unconfirmed.
- **The input heavy was likewise not pre-flighted.** That ANARCI step was also deselected. LICHEN accepted the sequence and returned output, which is weak evidence it parsed as a VH, but species, germline, and numbering quality are unknown here. The heavy reads as murine by framework motifs — again, uninspected by any tool.
- **No humanness, developability, or liability assessment was run.** These lights are raw generative output: CDRs are de novo, so glycosylation, deamidation, and oxidation motifs are unscreened, and paired CNN_P is unmeasured.
- **`numbering_scheme="IMGT"` had no effect on this run** — it only governs how `cdrs` is interpreted, and `cdrs` was `None`.
- **Defaults were a deliberate choice, not a recommendation for a real campaign.** `filtering=['Humatch']` was omitted partly for cost (~3.5 min) but mainly because it gates on the light chain alone and never sees the heavy, so it would not improve pairing quality. For a campaign, score the pairs with `humatch_classify` and select on CNN_P instead.
- **Each light is specific to this heavy.** Reusing them with any other VH is cross-pairing and voids LICHEN's co-optimization.
