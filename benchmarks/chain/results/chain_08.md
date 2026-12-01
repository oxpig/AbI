# chain_08

## Answer

The loop doing the binding is CDR-H3: Paragraph places 8 of 22 predicted paratope residues there — more than any other loop — including its four highest-scoring heavy-chain contacts at the apex insertions (112B Ile p=0.946, 112A Ser p=0.944, 112C Pro p=0.904). That loop is predicted **flexible with high confidence by both ITsFlexible predictors** (loop 0.334, against a high-confidence-flexible band of ≥0.12; anchors 0.845, against ≥0.80), while CDR-L3 in the same structure comes back rigid (0.025 / 0.487) — so this is a property of H3, not of the model. An 18-residue CDR-H3 whose apex both carries the paratope and moves is a real developability and affinity-maturation risk, not an incidental finding.

## What I ran

- `execute_anarci_number` (heavy, light) — both `is_antibody=True`, chain types H/L, quality GOOD, IGHV3-23*01 / IGLV4-69*01. **Took:** CDR-H3 = `AKDLRNMGSPISAMAEEN`, 18 residues spanning IMGT 105–117, which set every downstream residue window.
- `execute_predict_structure` (heavy+light, ABodyBuilder2) — **took:** `chain_08.pdb`, IMGT-numbered, `mean_bfactor=0.49` Å. Per-residue RMSPE climbs to 1.8–4.2 Å across H3 apex 110–115 while the rest of the Fv sits near 0.3–0.5 Å.
- `execute_run_paragraph` (`chain_08.pdb`, H/L, p≥0.734) — **took:** the paratope split by loop: H-CDR3 8, H-CDR2 5, L-CDR3 4, H-CDR1 2, H-FW 2, L-CDR1 1. H3 is the dominant contributor, so H3 is the loop to score.
- `execute_run_itsflexible` ×4 (`ab_chains="HL"`; H and L, `predictor="loop"` over IMGT 107–116 and `predictor="anchors"` over 105–118) — **took:** H3 0.334 / 0.845, both "high confidence flexible"; L3 0.025 / 0.487, both "low confidence rigid".
- `execute_run_scalop` (VH/VL) — **took:** H1-13-A, H2-10-B, L1-12-C, L3-9-A. Every other loop has a canonical form; H3 does not.

## Limits

- One unliganded predicted model plus propensity predictors. No ensemble, no amplitude in Å, no timescale, and no evidence about whether H3 orders on antigen binding.
- The paratope was predicted with no antigen present, so "the loop that does the binding" is a prediction. There is no experimental epitope here.
- The two flexibility signals are not independent: ABodyBuilder2's low confidence at the H3 apex (up to 4.2 Å) both supports the flexible call and degrades the coordinates ITsFlexible read.
- Nothing here speaks to affinity, specificity, or expression.
