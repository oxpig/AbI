## Answer

The defect is TAP's PPC (patches of positive charge), amber at 3.4538 on the input. A single light-chain substitution — K65Q in CDR-L2, light sequence position 50 — drops it to 1.2596 and turns all five TAP flags green; the heavy chain is unchanged. No residue Paragraph predicts as antigen-contacting was mutated: K65 scored below the 0.734 cutoff in the input, which is why it was chosen over the two stronger patch residues.

## What I ran

- `execute_anarci_number` — IGHV3-23\*04 / IGLV3-1\*01, human; took the IMGT numbering.
- `execute_check_liabilities` — H=4, L=4 motifs, all conserved Trp plus one DS site; took that the defect is not sequence-motif.
- `execute_run_tap` (single, `ncores=4`) — input PPC **3.4538 amber**; L 43 / PSH 149.9344 / PNC 0.3399 / SFvCSP 6.0 green. Took PPC as the objective.
- `execute_predict_structure` — parental model, `mean_bfactor` 0.279.
- `execute_run_paragraph` (cutoff 0.734) — the frozen constraint, 16 residues: H38, 57, 60, 61, 66, 107, 108, 114, 116; L37, 38, 40, 55, 56, 107, 109. Two patch residues (L-K37, L-K56) sit in it.
- `execute_suggest_liability_fixes` — rejected: its W→Y/F proposals hit paratope (H-W38, L-W107) or conserved structural Trp (41/52/118).
- `execute_mutate_sequence` ×6 — single edits L-K65Q, K36Q, R67Q, K114Q, H-K59Q, H-R80Q, each verified as one substitution.
- `execute_run_tap` (batch, 7 incl. parental control) — only L_K65Q reaches PPC green; K36Q 2.4066, R67Q 2.2935, K114Q 3.8254, H-K59Q 3.5647, H-R80Q 3.5283 stay amber.
- `execute_run_tap` (single, L_K65Q) — mode-matched "after": **PPC 1.2596**, five flags green, SFvCSP 4.0.
- `execute_run_paragraph` on the mutant and two parental replicates — control: H116 and L56 drop out of the parental's *own* re-predictions, so their loss is threshold noise, not mutation effect.
- `execute_run_scalop` — canonical forms H1-13-A / H2-12-A / L1-11-B / L3-9-A identical before and after.
- `execute_humatch_classify`, `execute_ablang2_score` — CNN_H=CNN_L=1.0 unchanged, CNN_P 0.198→0.343; PLL −0.8179→−0.8248.

## Limits

- K65 lies inside CDR-L2, so this is a CDR edit; only an assay can confirm affinity is untouched.
- The constraint is a prediction on a predicted structure, not epitope mapping; residues near the 0.734 cutoff flip between replicate runs.
- K65Q is itself predicted as a contact in the output model (p=0.769), having been a non-contact in the input.
- SFvCSP falls 6.0→4.0, still green, as the light chain sheds positive charge.
- Sequence liabilities are unchanged (H=4, L=4); the DS26-27 isomerization site remains, fixable by L-D26E as a second edit.
