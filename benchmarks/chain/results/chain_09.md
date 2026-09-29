# chain_09

## Answer
The masked residue at sequence position 63 is **serine (S)**. Two antibody language
models called it independently and agreed, each with S dominant over a distant
second: AbLang v1 at p=0.9882 (next: A, 0.0049) and AbLang2 at p=0.8538 (next: A,
0.0886). The framework is intact — position 63 falls in FR3, outside all three
CDRs, and the restored chain numbers completely as a human heavy chain (128/128
positions numbered, ANARCI `sequence_quality` GOOD, IGHV3-48*01 / IGHJ5*02).

## What I ran
- `execute_anarci_number` on the masked chain — confirmed `is_antibody=true`,
  `chain_type="H"`, species human, IGHV3-48*01 at 0.8673 V-gene identity; kept its
  CDR boundaries as the pre-restore baseline.
- `execute_ablang_restore` with `chain_type="heavy"`, mask taken from the in-place
  `*`, `device=cuda` — took `restored_to="S"` at position 63, probability 0.9882.
- `execute_ablang2_score` with `mask_positions_heavy=[63]`, heavy chain only
  (`chains="H"`), restore mode — took the independent top-5: S 0.8538, A 0.0886,
  F 0.0189, P 0.0135, T 0.0123.
- `execute_anarci_number` on the restored chain — took `numbered_positions`=128 of
  128, `sequence_quality`="GOOD", CDR2 spanning sequence positions 51–58 (so 63 is
  framework, not CDR), V-gene identity 0.9082, e-value 3.9e-56. A position-by-
  position diff against the masked input differs at position 63 only.

## Limits
- Both models return the *most likely* residue, not the original one. S is the
  IGHV3-48 framework consensus here, so a germline-biased model is expected to
  favour it; this is not proof the parental residue was S if that position had been
  deliberately engineered away from germline.
- ANARCI's CDR2 call changed between the two runs (TSRNSGI → TSRNSGII) and V-gene
  identity rose 0.8673 → 0.9082, which is more than one residue's worth. The `*`
  was perturbing ANARCI's alignment, so that identity gain is partly realignment
  and not a clean single-position delta.
- "Framework intact" here means numbering and region integrity plus a canonical
  human VH germline match. It is not a developability, stability or expression
  claim — no TAP, liability or structure tool was run.
- Single-chain analysis only. No light chain was supplied, so AbLang2 scored the
  heavy chain alone rather than in the paired mode it is built for.
