# apply_05

## Answer

Ten paired VH/VL antibody sequences were generated de novo with p-IgGen in unconditioned mode — called with neither a heavy nor a light chain, so both chains of every pair, CDRs included, are model output rather than derived from any input. Twenty generations were requested and all twenty passed p-IgGen's own start/end-token validation; the first ten are the delivered set. They are written to `piggen_denovo_10.csv` and `piggen_denovo_10.fasta` in `/scratch/fast/ziv/AbAI/outputs/claude_code/apply_05_2026-09-24_1636`, with the full tool return in `piggen_raw.json`.

## What I ran

- `execute_run_piggen(heavy=None, light=None, n=20, temperature=1.2, top_p=0.95, developable=False, bottom_n_percent=None)` — de novo mode, base model, the paper's generation protocol; `n=20` for 10 wanted because p-IgGen silently discards generations that fail its internal validation. Value taken: `n_generated=20` of `n_requested=20`, `mode="de_novo"`, each entry already split into `heavy` and `light` by the wrapper. The first 10 pairs are the answer.

That was the only tool call. Nothing failed, and nothing was retried.

## Limits

- **The pairs are unvalidated.** The plan included `anarci_number` (confirm each pair really is a VH plus a VL, and recover CDRs and germlines), `humatch_classify` (humanness) and `check_liabilities` (deamidation / oxidation / glycosylation motifs); the approved step selection kept only `run_piggen`, so none of those ran. Nothing here has been independently confirmed to number as an antibody variable domain — p-IgGen's start/end-token check is the model's own formatting test, not an external numbering or quality check.
- **The ten are the first ten, not the best ten.** With every scoring tool deselected there was no metric to rank on, so the set is generation order. Ten other pairs (11–20) of equal standing sit unused in `piggen_raw.json` if a ranked selection is wanted later.
- **`developable=False`** means the base model, not the developability-finetuned variant that was trained on sequences green on all four structure-based TAP metrics. These sequences carry no developability bias and no TAP evidence.
- **No target, no specificity.** Unconditioned generation produces plausible antibody-like sequences; it says nothing about what, if anything, they bind.
