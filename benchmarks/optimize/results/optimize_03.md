# optimize_03 — CDR-H3 redesign with the epitope held fixed

## Answer
I redesigned CDR-H3 at up to 3 of its 14 positions (IMGT 107, 115, 117) while every Paragraph-predicted paratope residue — including the four inside H3 (110 Leu, 111 Gly, 112A Arg, 112 Tyr) — kept its position and identity, so the antigen-contacting surface is unchanged. Seven candidates passed structural re-verification; the top pick C8 (H3 `ARVGGLGRYGGLDV` → `ARSGGLGRYGGIDF`) holds paratope identity 19/19 with a core-contact minimum of 0.864 and removes the parental LDV integrin motif (heavy liabilities 7 → 6). Direct AntiFold CDR-H3 sampling failed the constraint outright and was discarded.

## What I ran
- `execute_anarci_number` (H, L) — human IGHV6-1*01 / IGKV2-28*01, both GOOD; CDR-H3 is 14 aa over IMGT 105–117.
- `execute_predict_structure` (parental) — mean_bfactor 0.36.
- `execute_run_paragraph` (parental.pdb, H/L) — 19 paratope residues; H3 contacts 110 L 0.927, 111 G 0.929, 112A R 0.958, 112 Y 0.907. This set is the constraint.
- `execute_run_antifold` ×3 (`regions="CDRH3"`, `num_sequences=20`, `temperature` 0.20/0.30/0.50, seeds 1338332139/510953071/42781949) — 45 unique H3s, **none** preserved the paratope; wild-type recovery 0%/0%/2% at 110/111/112A.
- AntiFold per-residue CSV — perplexity marks 106/107/115/117 as the only tolerant non-paratope H3 positions (rest ≈1.0, fold-determined).
- `execute_ablang2_score` — parental PLL −0.3104; masked restore gave an independent alphabet (107 A/G, 115 M/I, 117 V/I); candidate PLLs −0.347 to −0.455.
- `execute_mutate_sequence` — built 11 candidates, varying the substitution at each position so no single edit is universal.
- `execute_check_liabilities` / `execute_run_scalop` — heavy liabilities 7 → 6 in the best designs; all canonical forms unchanged.
- `execute_humatch_classify` — CNN_H 0.999–1.000, CNN_P 0.996 → 0.898–0.991.
- `execute_predict_structure` + `execute_run_paragraph` on 8 candidates — paratope identity preserved 19/19 in all; mean |Δp| 0.016–0.029; C11 dropped core contact H112 Tyr 0.907 → 0.675 and was excluded.

## Limits
- "Epitope unchanged" is evidenced by a paratope *predictor* on a predicted structure, not by an antigen complex or binding assay; the true epitope was never given.
- The usable redesign budget is only 3–4 positions. Deeper H3 diversity is unreachable without touching contact or fold-determined residues.
- `execute_run_tap` failed (ENV: no Singularity or sabbox.sif on this host), so TAP flags are N/A and Hu-mAb was likewise unavailable; developability rests on liability counts alone.
- No GPU on this host; tools ran on CPU with identical output.
