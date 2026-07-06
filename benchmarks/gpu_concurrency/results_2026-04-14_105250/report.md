# GPU concurrency benchmark report

Generated: 2026-04-14T10:54:56.729430

## Serial baseline (per-tool, mean across trials)

| tool | mean duration (s) |
|---|---|
| antifold | 6.5 |
| humatch_humanise | 13.1 |
| ablang2_score | 3.3 |
| predict_structure | 6.5 |
| lichen | 8.2 |

## mixed_parallel_4

| trial | wall (s) | per-job durations | all OK? |
|---|---|---|---|
| 1 | 13.8 | ablang2_score=4.49s, antifold=7.75s, predict_structure=9.03s, humatch_humanise=13.79s | True |
| 2 | 12.31 | ablang2_score=5.21s, antifold=6.89s, predict_structure=9.43s, humatch_humanise=12.3s | True |

Per-tool slowdown vs serial baseline (parallel_dur / serial_dur):

| tool | slowdown factor (mean across observations) |
|---|---|
| ablang2_score | 1.46x |
| antifold | 1.13x |
| predict_structure | 1.42x |
| humatch_humanise | 1.00x |

## lichen_collision_2x

| trial | wall (s) | per-job durations | all OK? |
|---|---|---|---|
| 1 | 9.37 | lichen=7.55s, lichen=9.37s | True |
| 2 | 8.73 | lichen=7.83s, lichen=8.73s | True |

Per-tool slowdown vs serial baseline (parallel_dur / serial_dur):

| tool | slowdown factor (mean across observations) |
|---|---|
| lichen | 1.03x |

## Interpretation guide

- Slowdown < 1.3x and all OK → no broker needed. Delete planned GPU work.
- LICHEN collision >> 1.3x → keep LICHEN-only lock; skip full broker.
- Mixed parallel OOMs or significant slowdown → full broker warranted.
- LICHEN collision close to 1.0x → remove the LICHEN warning from abagent_reference.md.