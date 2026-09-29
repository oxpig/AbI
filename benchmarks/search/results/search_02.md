# search_02

## Answer

This CDR-H3 is **private**. Across 10M and 86M human heavy-chain OAS sequences, KA-Search returned no exact match and no near-match: the best CDR3-region identity was 0.75 (12/16 residues, Hamming distance 4), with nothing at or above 0.80. A public clonotype would be expected to recur near-identically across unrelated donors, and this 16-residue junction does not.

What *is* shared is the germline scaffold, not the clonotype. The top hits converge on IGHV3-23/IGHJ4 with a `SSSWYYFDY` C-terminal stretch — the germline-encoded ends of the query's own `ALDGGRESRSWYYFTY`. The private part is the non-templated middle (`DGGRESRS`) plus the `FTY` terminus, and that is where every hit diverges.

## What I ran

- `execute_anarci_number` — heavy chain, human, IGHV3-23*04 / IGHJ4*01, quality GOOD. **Took:** IMGT CDR-H3 = `ALDGGRESRSWYYFTY` (16 aa).
- `execute_run_kasearch` — `regions=["cdr3"]`, `length_matched=[True]`, `chain="Heavy"`, `keep_best_n=100`, `oasdb_tiny_20230111`. **Took:** top `Identity` = 0.75; 0 exact `cdr3_aa` matches; min Hamming 4 (1 hit at 4, 14 at 5, 85 at 6).
- `execute_run_kasearch` — same but `length_matched=[False]`, to catch shorter/longer near-relatives. **Took:** top `Identity` = 0.75; 0 exact matches.
- `execute_run_kasearch` — `regions=["whole"]`, `keep_best_n=50`, tiny DB, for framework context. **Took:** top `Identity` = 0.7903; median 0.7742 — the V-region is ordinary, the H3 is not.
- `execute_run_kasearch` — confirmation on `oasdb_small_20230111` (86M), `regions=["cdr3"]`, `length_matched=[True]`, `species="Human"`, `keep_best_n=100`. **Took:** top `Identity` still 0.75 (4 hits tied, from 3 unrelated donors across 2 studies); 0 exact; 0 at ≥0.80.

## Limits

- **Absence of evidence, bounded by the database.** OAS is a deep but incomplete sample of human repertoires. This shows the H3 is not public *in the 86M sequences searched*; it does not prove no human has made it. The full 2.4B-sequence OAS slice was not searched.
- **`keep_best_n=100` caps the returned hits, not the search.** Since nothing reached 0.80, the cutoff never bound — but I cannot report how many mid-identity relatives exist beyond the top 100.
- **Public/private is not a binding claim.** This says nothing about affinity, specificity, or developability. Private CDR-H3s are the norm for long junctions, not a defect.
- The framework carries several non-germline residues (e.g. `WGLGTLVTVSS`, `LHMSSLRDDDTAVYFC`), so this may be an engineered or heavily mutated sequence; the H3 search is unaffected either way.
