# Answer

`execute_suggest_liability_fixes` — it takes the VH sequence, finds the NG deamidation motif, reports its IMGT positions and region (CDR-H2), and returns ranked `suggested_fixes` with a risk label for each. Because the motif is inside a CDR, pair it with `execute_ablang2_score` on the paired VH/VL, masking the N (and/or G) position, so the top-5 likelihoods give context-aware alternatives rather than generic rules.

# Why

- `execute_suggest_liability_fixes` — kept: the only tool that maps a liability motif to concrete substitution suggestions; it is the direct answer.
- `execute_ablang2_score` (mask restore mode) — kept as a companion: ranks what the antibody's own context tolerates at that position, which matters for a CDR.
- `execute_check_liabilities` — ruled out: detects the NG motif but suggests nothing.
- `execute_mutate_sequence` — ruled out: applies a chosen mutation, does not propose one.
- `execute_run_antifold` (`regions="CDRH2"`) — ruled out as first choice: needs a predicted structure and redesigns the whole loop, not one motif.

# Limits

- Suggestions are candidates, not decisions — verify with `execute_run_paragraph` that the position is not paratope, keep to 1–2 CDR edits, and re-run `execute_run_scalop` to confirm the canonical form is unchanged.
- `suggest_liability_fixes` takes one chain at a time; pass the heavy chain.
- Re-run `execute_check_liabilities` after mutating to confirm no new motif was created.
