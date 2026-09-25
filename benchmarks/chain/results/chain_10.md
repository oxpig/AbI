# chain_10

## Answer

Essentially zero distance: ANARCI assigns this VH to human germline **IGHV1-46\*01 at identity 1.0**, with **IGHJ3\*02 also at 1.0**, so the V-region framework and the germline-encoded CDR-H1/H2 match the human germline exactly. Two independent humanness models concur — Humatch scores CNN_H 0.995 and Hu-mAb scores 1.0 against the hv1 model (threshold 0.725, margin +0.275) — and both pick the same hv1 family ANARCI did. The only part of the chain that departs from germline is CDR-H3, which is V(D)J-junction derived and therefore has no germline counterpart to be measured against.

## What I ran

- `execute_anarci_number` (heavy chain, default scheme) — took the germline assignment: **IGHV1-46\*01, identity 1.0** (plus IGHJ3\*02 at 1.0; chain_type H, species human, quality GOOD). This is the distance measurement itself, and its V-gene family is what told the next two tools which per-gene number to read.
- `execute_humatch_classify` (`csv_file` batch mode, heavy column only — single mode rejects a lone chain) — took **CNN_H 0.995** and the independent V-gene call **hv1**, which matches ANARCI's IGHV1-46.
- `execute_run_humab` (`score_only=True`, no `vgene_h` forced, so all seven heavy models were scored) — took **best_vgene hv1, score 1.0 vs threshold 0.725, margin +0.275, `is_human=true`**. Every other V-gene family scored below its own threshold, confirming hv1 as the assignment rather than a tie.

## Limits

- Identity 1.0 is computed over the aligned V region. **CDR-H3 is not covered by it** — a germline-identical framework says nothing about how unusual that CDR-H3 is, and CDR-H3 is a common source of immunogenicity and developability risk.
- Germline identity is not an immunogenicity result. A fully germline framework lowers anti-framework risk; it does not rule out T-cell epitopes or anti-idiotype responses. No immunogenicity tool was run.
- Heavy chain only. `cnn_l` and `cnn_p` came back as 0.0 purely because no light chain was supplied — they are artifacts, not scores, and no paired-humanness claim is supported.
- ANARCI's species field is an HMM best-match indication, not a species finding; per upstream it should not be the primary species annotation.
- Nothing here speaks to binding, expression, or stability — no structure, TAP, or liability tool was run.
