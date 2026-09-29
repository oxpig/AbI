# Answer

Use `execute_ablang_restore`. It is the AbLang v1 residue-restoration tool built for exactly this — unknown/missing positions marked with `*` (or passed as 1-indexed `mask_positions`) are filled in from the antibody language model. If the sequence is one chain of a known VH/VL pair, `execute_ablang2_score` in restore mode is the better call, since it conditions the fill on the partner chain.

# Why

- `execute_ablang_restore` — kept: purpose-built for restoring missing/truncated residues in a single chain; germline-focused, so gap-filling lands on plausible framework residues.
- `execute_ablang2_score` — kept as alternative: with `mask_positions_heavy`/`mask_positions_light` it runs restore mode over a paired VH/VL, giving cross-chain context; overkill for one orphan chain.
- `execute_mutate_sequence` — ruled out: applies mutations you already specify; it does not predict anything.
- `execute_anarci_number` — ruled out: numbers and delineates the sequence, does not fill residues (useful only to confirm where the gaps sit).
- `execute_run_antifold` / `execute_run_piggen` — ruled out: structure-conditioned redesign and de novo generation, not targeted infilling.

# Limits

- No sequence was provided; I could not confirm chain type or how the unknown positions are encoded.
- `chain_type` ("heavy"/"light") must be set correctly — a wrong value degrades the fill.
- Restore is argmax, not sampling: one answer per mask set, no confidence spread unless you vary the mask.
