# recommend_20

## Answer
Every extra germline framework substitution buys humanness but spends binding, and the cost is not spread evenly: edits at Vernier positions (IMGT 4, 27–36, 41, 42, 52, 53, 55, 84, 94, 118) and the VH–VL interface reshape CDR loop conformation, so those few positions carry most of the affinity risk while contributing no more score than any other. The right operating point is the *fewest* framework edits that clear the humanness threshold — use `execute_humatch_humanise` (framework-only, CDR-preserving), then re-score with `execute_humatch_classify` and stop climbing once CNN_P passes.

## Why
- `execute_humatch_humanise` — kept: the actual knob; mutates framework only, leaves CDRs intact.
- `execute_humatch_classify` — kept: gives CNN_H/CNN_L/CNN_P so you can stop at the minimum edit count.
- `execute_run_humab` — kept as an optional second humanness signal; slower, ask before running.
- `execute_predict_structure` + `execute_run_paragraph` — kept: flag which framework edits sit near paratope/Vernier residues.
- `execute_run_lichen` with `filtering=['Humatch']` — ruled out: gates on light chain alone, does not raise paired CNN_P, ~3× slower.
- CDR redesign via `execute_run_antifold` — ruled out: highest binding risk, last resort for TAP, not a humanization route.

## Limits
- Humanness scores are model predictions, not immunogenicity measurements.
- No affinity predictor here — binding loss is inferred structurally, never measured.
- Vernier/interface risk should be read per predicted structure, not from a fixed position list.
