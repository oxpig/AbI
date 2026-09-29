# recommend_04

## Answer
Use `execute_check_liabilities`. It scans a single chain for chemical-degradation motifs — deamidation (NG/NS/NT), isomerization (DG/DS), oxidation (M, W), N-glycosylation (NxS/T), free cysteine, and fragmentation sites — and returns each motif with its IMGT positions, count, and risk level. Run it once per chain (heavy and light separately).

## Why
- `execute_check_liabilities` — kept: exactly the motif scanner for chemically fragile spots; CPU-only, ~0s.
- `execute_suggest_liability_fixes` — natural follow-up, not the answer: it proposes mutations, so it presupposes you already want to fix rather than find.
- `execute_run_tap` — ruled out: developability flags (patches, CDR length, charge), not chemical degradation motifs.
- `execute_anarci_number` — ruled out: numbering/annotation only; useful to interpret positions, finds no liabilities.
- Structure/humanness tools (`predict_structure`, Humatch/Hu-mAb) — ruled out: unrelated axis.

## Limits
- No sequence was supplied in the request, so nothing was run — the recommendation is tool selection only.
- The tool is a motif-pattern scanner: it flags sequence risk, not confirmed degradation. Solvent exposure and CDR context decide whether a flagged site actually matters; pair with structure or TAP before acting.
- Call it per chain — it takes one `sequence` at a time.
