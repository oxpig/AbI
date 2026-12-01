## Answer

Use `execute_run_tap` — TAP is the structure-based developability screen, returning the five Therapeutic Antibody Profiler flags (CDR length, PSH, PPC, PNC, SFvCSP) against the clinical-stage antibody distribution. Pair it with `execute_check_liabilities` on each chain, since TAP does not catch sequence-motif liabilities (NG/DG deamidation, NxS/T glycosylation, DP/DS isomerisation, free Cys, Met oxidation). Run both on the paired VH+VL; that combination is the standard developability read.

## Why

- `execute_run_tap` — kept: the only tool giving the structure-based developability metrics and flags; needs both heavy and light.
- `execute_check_liabilities` — kept as a complement: instant, CPU-only, covers the sequence-motif risks TAP is blind to.
- `execute_suggest_liability_fixes` — ruled out for assessment: proposes mutations, so it belongs to the fix step, not the "does it have problems?" question.
- `execute_predict_structure` — ruled out: TAP builds its own ABodyBuilder2 model internally; a separate fold adds nothing here.
- `execute_humatch_classify` / `execute_run_humab` — ruled out: humanness/immunogenicity, a different axis than developability.

## Limits

- No sequence was supplied with the question, so nothing was run — this is a tool recommendation only.
- TAP needs a paired VH and VL; a single chain will not score.
- TAP flags are distribution-based (amber/red vs clinical-stage antibodies), not experimental measurements — treat flags as triage, not verdicts.
