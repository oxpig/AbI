# explain_17

## Answer

Hu-mAb splits the pair: the heavy chain passes as human, the light chain does not. The heavy scores 0.93 against the hv3 model's 0.575 threshold, clearing it by 0.355 — a comfortable pass. The light chain's best-matching model is lv6 at 0.73 against a 0.86 threshold, missing by 0.13, so the pair fails Hu-mAb overall and the light chain is the only thing standing between this molecule and a human call.

## What I ran

`execute_run_humab` — `score_only=True`, `name="explain_17"`, no `vgene_h`/`vgene_l` (Hu-mAb chose its own best-matching V-gene model per chain) and no `threshold_h`/`threshold_l` override, so the published per-V-gene thresholds applied. I took the per-chain `best_score` / `best_threshold` pair: heavy hv3 0.93 vs 0.575 (`is_human` true), light lv6 0.73 vs 0.86 (`is_human` false), with `light_family` returned as `l` (lambda).

## Limits

- **The zeros are not failures.** Hu-mAb's per-V-gene models are specialist binary classifiers, so an hv3 sequence scoring 0.0 on the hv1/hv2/hv4–hv7 models means "not this V-gene", not "extremely non-human". Only the best-matching model's score carries meaning; reading the full table as a humanness gradient would be wrong.
- **No residue-level attribution.** The output is one score per chain per V-gene. It does not identify which framework positions cost the light chain its 0.13, so it cannot by itself direct a fix.
- **The light was judged against lambda models**, on the family call Hu-mAb makes internally from ANARCI. If that call is wrong, the entire light table was scored against the wrong model set and the verdict does not hold.
- **Single model, narrow margin.** You deselected Humatch, so there is no independent humanness read. A 0.13 shortfall is close enough to the threshold that a second model could plausibly land on the other side of it; treat the light chain as borderline rather than decisively non-human.
- **Per-chain verdict only.** Hu-mAb returns `is_human` per chain and no paired score, so the pass/fail for the molecule is my composition of two chain results, not a number the tool produced.
- **Score mode only.** No humanisation was run, so this says nothing about how many mutations would be needed to bring the light chain over 0.86.
