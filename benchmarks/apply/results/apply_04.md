# apply_04

## Answer

All three unknown positions were filled by AbLang v1 restore, which returned a single completed 128-residue heavy chain: position 37 → **V**, position 49 → **A**, position 74 → **N** (1-based sequence positions), each with model probability ≥ 0.9994 and the runner-up residue at ≤ 0.0002. The completed sequence is:

`EVQLVESGGGLVQPGGSLRLSCAASGFTFSSYWMSWVRQAPGKGLEWVANIKQDGSEKYYVDSVKGRFTISRDNAKNSLYLQMNSLRAEDTAVYYCARDRRLLHYYDSSGYVDYFDYWGQGTLVTVSS`

All three masks fall in framework (two in FWH2, one in FWH3), so no CDR residue was inferred or changed.

## What I ran

- `execute_ablang_restore` — `sequence` = the 128-char input with the three `*` markers retained, `chain_type="heavy"`, `device` default (resolved to `cuda`); took `restored_sequence` plus the per-position top-5 likelihoods: 37→V 0.9996, 49→A 0.9997, 74→N 0.9994, `positions_restored=3`.

## Limits

- **Single model, no cross-check.** The plan included an AbLang2 restore-mode second opinion and an `anarci_number` validation of the completed chain; both were deselected from the step list, so the three residues rest on one model's argmax and the chain was never re-numbered to confirm it now reads as a complete heavy chain. The quoted probabilities are AbLang v1's internal confidence, not agreement between independent tools.
- **AbLang v1 is germline-biased.** It returns the most germline-typical residue for the context, so at a site where the real molecule carries a deliberate engineered or somatically-mutated residue the restore will pull it back toward germline. Position 49 is the one to treat with most caution: the surrounding `...GKGLEWV·N...` framework accommodates more than one residue across human VH germlines, and AbLang's near-certainty reflects its training prior rather than evidence about this particular antibody.
- **Restore is argmax, not a sample.** One sequence was produced, not a ranked set of alternatives; if any of the three sites matters experimentally, the runner-up residues (A at 37, T at 49, S at 74) are the only alternatives this run surfaced.
- No numbering, liability, humanness or developability assessment was run on the completed sequence — this is a fill-in only.
