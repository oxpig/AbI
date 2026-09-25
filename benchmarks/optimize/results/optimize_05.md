## Answer

The only genuinely actionable liability in this heavy chain is an Asp-isomerization `DS` motif in CDR-H3 (IMGT 111C–112D); one conservative D→E substitution removes it and drops the measured count from 5 to 4. Three of the four survivors are the invariant framework/J tryptophans at IMGT 41/52/118 — flags, not targets — so 3 is this scanner's floor on any human VH, reached only by also neutralising the N-terminal Glu.

## What I ran

- `execute_anarci_number` — heavy, human, IGHV3-48*03/IGHJ3*02, quality GOOD; CDR-H3 carries insertion codes 111A–112D.
- `execute_check_liabilities` — parental `total_liabilities = 5` (the *before*).
- `execute_suggest_liability_fixes` — D→E / S→A for the `DS`; no standard substitution for the N-terminal E; W→Y/F at "low" risk, rejected.
- `execute_mutate_sequence` — `D111E`/`S112A` returned `success=True` with `sequence_changed=False` ("Position 111 has 'Y', not 'D'"); I trusted the diff, not the return code.
- `execute_check_liabilities` on each rebuilt variant — D→E = 4, S→A = 4, D→E + E1D = 3 (the *after*).
- `execute_run_scalop` — H1-13-A / H2-10-B, unchanged in the parental and every variant.
- `execute_ablang2_score` — PLL −0.141 parental vs −0.274 / −0.310 / −0.331; masked restore returns W at p ≈ 0.97–0.98 at IMGT 41/52/118, and D at p = 0.94 (E second) at 111C.

## Limits

- The edit sits in CDR-H3 at a position AbLang2 scores as strongly determined (p(D) = 0.94); binding was not tested. E was chosen as the model's own second choice and retains the charge, but this is a real risk, not a free edit.
- `execute_mutate_sequence` cannot address insertion-coded IMGT positions, so all variants were built by sequence-index substitution and re-validated with ANARCI — these sequences are mine, not a tool's output.
- The three Trp flags are an artefact of the scanner counting vernier positions; every human VH scores ≥ 3. Do not read "3 remaining" as residual risk.
- SCALOP assigns no canonical form to H3, so nothing independently validated the loop I changed.
- No light chain was supplied: TAP, CNN_P and structure confidence were not run, so developability is only half assessed.
- The E1D candidate trades a CMC-managed attribute for a non-germline N-terminus — a lower count, not necessarily a better molecule.
