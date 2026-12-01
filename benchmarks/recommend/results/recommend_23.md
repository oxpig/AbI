## Answer

Filter on quality first, then pick for diversity — not the top 10 by score. Screen all 200 with `execute_run_tap`, `execute_check_liabilities` and `execute_humatch_classify`, keep the clean survivors, fold them with `execute_predict_structure`, cluster with **`execute_run_space2`**, and take the best-scoring representative of each of 10 clusters. The exact function name for the selection step is `execute_run_space2`.

## Why

- `execute_run_tap` — kept: batch developability screen (~4s/ab amortized) removes red-flag candidates cheaply.
- `execute_check_liabilities` — kept: free CPU scan for deamidation/glycosylation/oxidation motifs.
- `execute_humatch_classify` — kept: fast humanness gate so survivors are all deliverable.
- `execute_predict_structure` — kept: SPACE2 needs IMGT-numbered PDBs with H/L chains.
- `execute_run_space2` — kept: the actual diversity engine; clusters by structural CDR similarity so the 10 are genuinely different solutions.
- Sequence-identity/Hamming ranking alone — ruled out: cheap, but near-duplicate CDR conformations survive it.
- `execute_run_kasearch`, `execute_lichen_score` — ruled out: repertoire/generation scoring, not subset selection.

## Limits

- SPACE2 defaults to `length_tolerance="same_length_only"`, so any CDR-length change becomes its own cluster and looks maximally diverse; relax it if lengths vary.
- If fewer than 10 clusters appear, take second-best members of the largest clusters rather than loosening the quality filters.
- Every retained amber TAP flag needs a per-candidate justification.
