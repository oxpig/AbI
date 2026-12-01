# search_06

## Answer

Yes — OAS holds many antibodies carrying a CDR-H3 like the query's on a genuinely
different framework. Searching the loop alone returned **57 unique hits** whose V-gene is
not the query's IGHV4-39, spanning all six human VH families (IGHV1-6, 22 distinct
V-genes), with framework identity as low as **42.9%**. The best is `ARRLSDEIWKNWFDP` on
IGHV1-18*01 at **0.800** CDR-H3 identity (12/15) and only 44.0% framework identity — the
query's own loop character on a near-maximally foreign scaffold.

## What I ran

- `execute_anarci_number` on the query — IGHV4-39*01 / IGHJ5*02, CDR-H3 `ARRLSVEQWENWFDP`
  (15 aa, IMGT). This V-gene defines what the hits must differ from.
- `execute_run_kasearch`, `regions=["cdr3"]`, `chain="Heavy"`, `length_matched=[True]`,
  `keep_best_n=30`, `oasdb_tiny_20230111` — top CDR-H3 identity **0.7333**.
- `execute_run_kasearch`, same with `length_matched=[False]` — also **0.7333**; additionally
  surfaced shorter loops (13-aa `ARGLSVEYNWFDP`, IGHV1-69*01).
- `execute_run_kasearch`, `regions=["cdr3"]`, `length_matched=[False]`, `keep_best_n=30`,
  `oasdb_small_20230111` (86M) — top CDR-H3 identity **0.800**, and the most divergent
  frameworks of the whole run (IGHV1-2*02 at 0.429, IGHV1-18*01 at 0.440).
- `execute_run_kasearch`, `regions=["whole"]`, `keep_best_n=10` — contrast baseline: top identity
  **0.9593**, but all 10 hits IGHV4-39*01 at **100%** framework identity with unrelated CDR-H3s.
- ANARCI IMGT re-numbering of every hit, scoring identity over framework positions only
  (1-26, 39-55, 66-104, 118-128) so the framework metric is independent of the searched CDR.

Best different-framework hits: IGHV1-18*01 `ARRLSDEIWKNWFDP` (0.800 / fr 0.440);
IGHV1-2*02 `ARRLSSSWNNWFDP` (0.733 / 0.429); IGHV1-8*03 `ARASSLEWENWFDP` (0.733 / 0.440);
IGHV5-51*01 `ARRLAVSGWWNWFDP` (0.733 / 0.505). 31 of the 57 sit below 60% framework identity.
Per-hit table: `cdr3_hits_union_different_framework.csv`.

## Limits

- **0.800 is the ceiling.** Part of that identity is the germline IGHJ5-encoded `NWFDP`
  stem, shared by thousands of unrelated clones. The top hit does independently recover the
  distinctive `ARRLS` N-terminal core, but most hits match on the stem alone.
- These are unpaired BCR reads — **no light chain and no binding data**. A similar CDR-H3
  on a different framework is a hypothesis for scaffold transfer, not evidence that any hit
  binds the same antigen or that the loop keeps its conformation. Framework swaps routinely
  perturb CDR-H3 geometry via the Vernier zone, none of which this search tests.
- All hits are human B-cell repertoire. `species="Any"` was inert on the tiny database
  (human heavy only); the small database does span other species, but no non-human sequence
  ranked in its top 30, so no cross-species framework was retrieved.
