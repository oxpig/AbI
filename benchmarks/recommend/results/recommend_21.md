# Answer

Use `execute_humatch_classify` as the default and the priority signal: a paired CNN that scores VH, VL and the pairing together (CNN_H / CNN_L / CNN_P) in ~8s and names the top V-gene, so it is the one to run on every variant and to select on. Use `execute_run_humab` (`score_only=True`) as the complementary second opinion: per-V-gene Random Forests that give a threshold-calibrated human / not-human call with a margin, per chain, and accept a single chain alone. In the gated workflow a variant should pass both before it is kept — Humatch first, Hu-mAb to confirm.

# Why

- `execute_humatch_classify` — kept as default: only tool giving a *paired* humanness score (CNN_P), fast enough to run on a whole pool.
- `execute_run_humab` — kept as the second, orthogonal signal: different model class (RF, not CNN) with explicit per-V-gene thresholds, so it answers "is this human?" rather than "how human-looking?".
- `execute_humatch_humanise` / `run_humab(score_only=False)` — ruled out here: they edit sequences, they do not score.

# Limits

- Hu-mAb is slower and runs in the SAbBox container; ask the user before invoking it.
- Batch `humatch_classify` derives CNN_H/CNN_L from best-scoring V-gene columns; single mode reads Humatch's own values.
- Neither tool measures immunogenicity directly — both are sequence-likeness proxies.
