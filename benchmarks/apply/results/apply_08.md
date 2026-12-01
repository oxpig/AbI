# apply_08

## Answer

Nine diversified variants of the input pair, differing from the parental only at heavy-chain IMGT 70, 85 and 95 (all FWH3 framework) — six single mutants, two doubles and one triple, listed with the parental in `variants_apply_08.csv`. AbLang2's masked argmax at all three positions is the parental residue (S 0.78, N 0.68, R 0.71), so the panel was built from the model's ranked alternatives above a 1% floor rather than from the restored sequence, which came back identical to the input. The light chain and all six CDRs are unchanged in every variant.

## What I ran

- `execute_mutate_sequence` (probe, `mutations="A70A, A85A, A95A"`) — deliberate mismatch to read the IMGT→sequence mapping out of the failure reasons: IMGT 70 = S at index 63, 85 = N at 77, 95 = R at 87.
- `execute_ablang2_score` (restore, `mask_positions_heavy=[63,77,87]`, light supplied as paired context, `mask_positions_light=None`) — argmax restored the parental residue at all three; alternatives ≥1% were **70**: F .075, P .073, A .042, Y .014; **85**: S .172, D .076, K .035, T .018; **95**: G .095, T .094, S .072, K .024.
- `execute_ablang2_score` (restore, masks `[63]`, `[77]`, `[87]` singly) — same ordering conditioned on the other two native residues (95: R .711, then T .104, G .076).
- `execute_mutate_sequence` ×9 (`S70F`, `S70A`, `N85S`, `N85D`, `R95T`, `R95G`, `S70F,N85S`, `N85S,R95T`, `S70F,N85S,R95G`) — all applied, 0 failed; diffs confirm only the intended indices changed.

Ranked by the product of the per-position masked marginals: D3 (N85S) .172 > D6 (R95G) .095 > D5 (R95T) .094 > D4 (N85D) .076 > D1 (S70F) .075 > D2 (S70A) .042 > D8 .016 > D7 .013 > D9 .001.

## Limits

- Nothing downstream was scored — humanness, TAP, liabilities and structure were outside the approved step list, so developability is unverified.
- The ranking is a product of three independent masked marginals, not a paired likelihood of the finished variant (score mode was deselected). It orders plausibility, not fitness.
- R95 is the only charged residue of the three; R→G/T/S drops a positive charge and shifts net Fv charge — relevant to the TAP charge metrics that were not run.
- P at position 70 cleared the 1% floor (.073) but was excluded: a framework proline is a backbone-conformation risk.
- IMGT 85 and 95 sit adjacent to Verniers 84 and 94; CDR support was not checked structurally.
