# recommend_02

## Answer
Use `execute_run_humab` in its default scoring mode (`score_only=True`). Hu-mAb (Marks et al. 2021) scores each chain against per-V-gene Random-Forest models and returns, for every V-gene, the score alongside that gene's **published threshold**, plus the margin and an `is_human` verdict (human if any V-gene score clears its own threshold). No other installed humanness tool ships a per-V-gene cutoff.

## Why
- `execute_run_humab` — kept: per-V-gene RF scores with published thresholds returned directly (`best_vgene`, `best_score`, `best_threshold`, `best_margin`).
- `execute_humatch_classify` — ruled out as the answer: CNN_H/CNN_L/CNN_P are continuous humanness scores with no published per-V-gene threshold (the ~0.95 cutoff is a working heuristic); still the right *first* humanness read.
- `execute_anarci_number` — ruled out: assigns germline/species, not a humanness score.
- `execute_humatch_humanise` / `execute_run_humab(score_only=False)` — ruled out: these edit sequences; the ask was scoring only.

## Limits
- Project convention: run Humatch first and treat it as the prior; Hu-mAb is the complementary second signal — and ask the user before running it.
- Runs inside `sabbox.sif`, ~15 s per scoring call; light-chain family (kappa/lambda) is inferred via ANARCI and only that family's models are scored.
