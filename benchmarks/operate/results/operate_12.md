## Answer

AbLang restored all three masked framework-3 positions to the IGHV1-18 germline residues: position 75 → **S**, 81 → **M**, 87 → **R** (probabilities 0.999, 0.999, 0.999). The result reads `...RVTMTTDT[S]TSTAY[M]ELRSL[R]SDDTAVYYCAR...`, an exact match to the IGHV1-18*01 FR3 germline, and the model is effectively certain at every position — the runner-up residue never exceeds p = 0.0005. The full restored chain is in `ablang_restore.json` in the run directory.

## What I ran

- `execute_ablang_restore` — `chain_type="heavy"`, `mask_positions=None` (the three `*` in the input carried the mask), `device=None` → resolved to `cuda`. Took: the three restored residues S/M/R at sequence positions 75/81/87 with their top-5 likelihoods.
- `execute_anarci_number` — run on the *restored* sequence (not the masked one), `chain_name="VH_restored"`. Took: confirmation of `chain_type="H"` and the germline call `IGHV1-18*01` at identity 1.0, which is what lets me say the restored residues are germline rather than merely high-likelihood.

## Limits

- I passed `chain_type="heavy"` from reading the sequence, and only confirmed it with ANARCI afterwards. The confirmation came back clean, so the parameter was right, but it was an assumption at the moment of the call.
- AbLang restore is **argmax, not a sample** — it returns one residue per masked position, so this is the single most likely reconstruction, not a set of plausible alternatives. If you want diversity at these positions, vary the mask or use AbLang2's restore mode instead.
- The near-1.0 probabilities reflect how strongly conserved FR3 is in this germline, not independent experimental evidence. AbLang is germline-focused, so it will pull an ambiguous framework position toward germline by construction; that is the right behaviour for restoring lost residues, and the wrong prior if these positions were deliberately non-germline in the parental antibody.
- V-gene identity of 1.0 is ANARCI's own alignment score against its germline HMMs, and ANARCI's species field is an indication rather than a finding — I did not independently verify species.
