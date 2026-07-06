# LICHEN concurrency benchmark

Generated: 2026-04-14T11:24:56.433747

## n10

- Serial mean per call: **11.1s** (n=2)
- Parallel mean per call: **11.3s** (n=4)
- **Slowdown factor: 1.02x**

| trial | mode | wall (s) | per-job durations | all OK? |
|---|---|---|---|---|
| n10_serial_trial1 | serial | 10.81 | 10.81s | True |
| n10_serial_trial2 | serial | 11.35 | 11.34s | True |
| n10_parallel_trial1 | parallel | 12.1 | 12.06s, 12.1s | True |
| n10_parallel_trial2 | parallel | 10.92 | 10.05s, 10.92s | True |

## n10_humatch

- Serial mean per call: **181.4s** (n=2)
- Parallel mean per call: **203.0s** (n=4)
- **Slowdown factor: 1.12x**

| trial | mode | wall (s) | per-job durations | all OK? |
|---|---|---|---|---|
| n10_humatch_serial_trial1 | serial | 182.53 | 182.53s | True |
| n10_humatch_serial_trial2 | serial | 180.24 | 180.24s | True |
| n10_humatch_parallel_trial1 | parallel | 206.31 | 197.86s, 206.3s | True |
| n10_humatch_parallel_trial2 | parallel | 204.58 | 203.14s, 204.58s | True |

## Decision

- Slowdown < 1.3x → LICHEN warning in abagent_reference.md can be removed.
- Slowdown 1.3x–3x → soften warning (mention contention, don't forbid).
- Slowdown > 3x → keep warning as-is (or add a LICHEN-only lock).