## Answer

KA-Search found 10 OAS heavy chains matching the query, the closest at **0.9237 whole-domain identity** (human, `IGHV3-23*01` / `IGHJ4*02`, unsorted B cells, Soto et al. 2019). All ten hits fall in a narrow band, 0.9076–0.9237, and every one is human, heavy, and assigned the same V and J genes as the query — so the framework is a common, heavily-sampled human IGHV3-23 scaffold. None reproduces the query's CDR3 (`ANRFSATRQDY`); the top hit's is `ANRWSASRGDY`, so these are framework look-alikes, not binding relatives.

## What I ran

- `execute_anarci_number` — the query sequence. Returned `chain_type="H"`, species human, V gene `IGHV3-23*01` (0.929 identity). **Used it to set `chain="Heavy"`** rather than assuming the chain.
- `execute_run_kasearch` — `chain="Heavy"`, `regions=["whole"]`, `length_matched=[False]`, `species="Any"`, `keep_best_n=10`, `database=oasdb_tiny_20230111`, `n_jobs=4`. **Took the top-hit Identity, 0.9237**, plus the ten hits' metadata.

KA-Search searches Observed Antibody Space for the sequences most similar to a query by **sequence identity over a chosen region**. Every sequence is aligned on ANARCI's canonical 200-position numbering, so identity is counted position-by-position across exactly the region requested — whole domain, all CDRs, CDR3, or custom positions — and hits come back ranked by Identity with their OAS metadata.

Parameter reasoning: you asked for closest overall matches, which maps to `regions=["whole"]` and `length_matched=[False]` (length matching only matters for a CDR3 search). `chain="Heavy"` came from the ANARCI call, not from eyeballing the sequence. `keep_best_n=10` is the default and enough to see whether the top hit stands out. `n_jobs=4` matches the available cores; it parallelises the metadata lookup, which dominates runtime. You chose the `tiny` database over my `small` recommendation — defensible here, since `tiny` holds human heavy chains only and the query is exactly that.

## Limits

- **`species="Any"` did nothing.** The `tiny` database is human-heavy-only, so the species filter is inert and the all-human result is a property of the database, not a finding about the query's origin. A non-human or light-chain search needs `small` or `full`.
- **`tiny` is 10M of OAS's 2.4B.** Closer matches very likely exist; 0.9237 is a floor on the true best identity, not the best available. `small` (86M) or `full` are the escalation.
- **Whole-domain identity is framework-dominated.** A 0.92 hit with a different CDR3 says little about shared binding. A `regions=["cdr3"]` search with `length_matched=[True]` is the right query for relatives.
- Whole-domain and CDR3 identities are not comparable; these numbers are whole-domain only.
