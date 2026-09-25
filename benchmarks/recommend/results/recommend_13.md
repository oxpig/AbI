# Answer

Use `execute_run_kasearch` — it searches the Observed Antibody Space (OAS) repertoire database with KA-Search and returns the nearest natural antibodies with sequence-identity scores. That is the direct evidence for "has something like this been seen in a human repertoire?". Run it on the heavy chain over `regions=["whole"]` and again over `["cdr3"]`, since whole-chain identity is dominated by framework while CDR3 identity is the informative signal.

# Why

- `execute_run_kasearch` — kept: the only tool that queries observed repertoires (OAS) and reports identity to real human sequences.
- `execute_humatch_classify` / `execute_run_humab` — ruled out: they score how human-*like* a sequence looks from a model, not whether it was actually observed.
- `execute_anarci_number` / `execute_run_scalop` — ruled out: germline and canonical-form assignment, no repertoire evidence.
- `execute_run_space2` — ruled out: clusters structures you supply, not a repertoire search.

# Limits

- Default DB (`oasdb_tiny_20230111`, 10M seqs) is **human heavy chains only**; `chain="Light"` asserts and `species=` is inert. Switch to `oasdb_small_20230111` for light chains or other species.
- Absence of close hits on the tiny DB is weak evidence — it is a 10M subsample of a 2.4B-sequence resource.
