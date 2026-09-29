# apply_09

## Answer

All 40 variants are real antibodies — ANARCI numbered all 80 chains cleanly (27 kappa, 13 lambda) — so this is a graded ranking, not a pass/fail one. Ranked most to least antibody-like by p-IgGen's paired mean per-token log-likelihood: **v04, v36, v37, v14, v24, v18, v15, v13, v28, v12, v17, v08, v32, v35, v07, v34, v25, v16, v03, v27, v10, v11, v05, v20, v33, v26, v09, v19, v01, v31, v23, v22, v06, v40, v30, v02, v38, v39, v21, v29** — spanning −0.480 (v04) to −1.512 (v29), i.e. per-token perplexity 1.62 to 4.54. AbLang2 scores the same set independently and agrees closely (Spearman ρ = 0.899, n = 40), and ANARCI germline V-identity falls from ~1.00 across the top five to 0.77–0.91 at the bottom, so three separate signals point the same way.

## What I ran

- `execute_anarci_number` — all 80 chains individually. Every chain returned `is_antibody=true`, `sequence_quality="GOOD"`. **Took:** no variant disqualified on validity, plus per-chain germline V-identity (1.00 at the top of the ranking, 0.765/0.862 for v29 at the bottom).
- `execute_run_piggen` — scoring mode with `heavy=` and `light=` both supplied, `developable=False`. **Took:** `log_likelihood` per variant, the mean per-token value, which is length-normalised and therefore comparable across variants of different length. This is the ranking key. Range −0.480 to −1.512.
- `execute_ablang2_score` — paired, no `mask_positions_*`, so SCORE mode, `chains="HL"`. **Took:** `pseudo_log_likelihood` per variant, −0.077 (v24) to −0.751 (v29). Used only as an agreement check, not to set the order.

## Limits

- The two models disagree most on v26 (13 places), v03 (12) and v08 (11). Treat mid-table order as soft; the top-10 / bottom-10 split is stable under both.
- Adjacent ranks often differ by <0.01 nats — well below the models' resolution. Read the ranking in bands, not as 40 distinct tiers.
- "Antibody-like" here means sequence likelihood under models trained on natural repertoires. That partly rewards germline proximity, so a well-folded but heavily engineered antibody would score low on this axis.
- No structural or developability tool was run, so none of this is an expression, stability or manufacturability claim.
