# LICHEN concurrency benchmark

Generated: 2026-04-14T11:07:41.914842

## n10

- Serial mean per call: **10.8s** (n=2)
- Parallel mean per call: **12.0s** (n=4)
- **Slowdown factor: 1.11x**

| trial | mode | wall (s) | per-job durations | all OK? |
|---|---|---|---|---|
| n10_serial_trial1 | serial | 10.56 | 10.56s | True |
| n10_serial_trial2 | serial | 10.95 | 10.94s | True |
| n10_parallel_trial1 | parallel | 12.67 | 12.0s, 12.66s | True |
| n10_parallel_trial2 | parallel | 11.71 | 11.52s, 11.7s | True |

## Decision

- Slowdown < 1.3x → LICHEN warning in abagent_reference.md can be removed.
- Slowdown 1.3x–3x → soften warning (mention contention, don't forbid).
- Slowdown > 3x → keep warning as-is (or add a LICHEN-only lock).