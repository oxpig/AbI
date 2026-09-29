# Answer

Use `execute_run_piggen` in scoring mode — pass both `heavy` and `light` for each of the 40 pairs and rank by the returned `log_likelihood`. It is a paired-chain antibody language model, and its score is a mean per-token log-likelihood, so it is length-normalised and directly comparable across variants of different length. `execute_ablang2_score` (paired pseudo-log-likelihood) is an equally defensible second opinion; running both and checking rank agreement is cheap.

# Why

- `execute_run_piggen` — kept: supplying heavy + light puts it in scoring mode, giving a length-normalised paired likelihood that is exactly "how antibody-like is this sequence".
- `execute_ablang2_score` — kept as alternative: paired VH/VL pseudo-log-likelihood, also mean-per-token and comparable across variants.
- `execute_humatch_classify` — ruled out: CNN_P measures *humanness* / V-gene match, not general antibody-likeness.
- `execute_lichen_score` — ruled out: scores the light chain conditioned on the heavy, not the pair; perplexity did not separate cognate from cross-paired lights.
- `execute_run_tap` / `execute_check_liabilities` — ruled out: developability and motif risk, a different axis.

# Limits

- Scoring is one pair per call — loop all 40 inside a single operator, don't spawn 40.
- Keep `developable` consistent (default `False`) across all 40, or the scores aren't comparable.
- Reject sequences with X, `*`, or lowercase — p-IgGen errors rather than coercing.
