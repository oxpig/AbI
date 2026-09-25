# explain_13

## Answer

LICHEN returned all 10 light chains and scored them across a perplexity range of 1.29 to 2.06, but that number measures how *typical* each light is to the model, not how well it will pair with this heavy — the project's own calibration of this scorer found cognate and cross-paired lights indistinguishable (1.984 vs 1.997, identical medians). So the ranking tells you which outputs LICHEN is most confident about, which is close to saying which are most germline-conventional, and nothing about binding. The set is also narrower than the count suggests: all 10 are kappa, eight share one of two framework-1 variants, and the two top-scoring lights differ at only 3 positions — so the head of the ranking is one solution, not two.

## What I ran

- `execute_anarci_number` — heavy chain only, as a pre-flight. Valid human VH, `IGHV4-30-2*07` at 0.939 identity, `sequence_quality=GOOD`. Took: confirmation the input was worth generating against.
- `execute_run_lichen` — `n=10`, `germline_seed=None`, `cdrs=None`, `filtering=None` (fully unconstrained, so the κ/λ and framework spread would be the model's own rather than imposed). Took: `n_generated = 10`.
- `execute_lichen_score` — all 10 VH/VL pairs. Took: perplexity, 1.29 (best, L01) to 2.06 (worst, L02). Length-normalised, so comparable across the 106–113 aa outputs.

## Limits

- **Perplexity is not a pairing test.** It is recorded in this project as failing to separate cognate from cross-paired lights. Do not select on it as though it predicted binding or complementarity.
- **The companion `log_likelihood` is a sum over the light**, so across the 106–113 aa spread here it is not comparable between candidates; only perplexity is. The 113 aa L07 scoring −43.56 is not therefore worse than the 106 aa L01 at −27.04.
- **Nothing here measured humanness, developability, liabilities or structure** — you scoped the run to LICHEN, so Humatch (CNN_L/CNN_P), TAP and liability motifs were not run. The 10 are unscreened on every axis except LICHEN's own confidence.
- **The κ call and framework grouping are read off the raw sequence,** not from a numbering tool — no ANARCI run was made on the lights.
- Low perplexity rewards conventionality. The highest-perplexity outputs are the model's least certain, which is not the same as the worst candidates.
