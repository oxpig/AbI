# chain_06

## Answer
The query heavy chain is human **IGHV3-48\*03** (95.9 % identity to that germline, paired with IGHJ6\*01), and OAS holds abundant relatives on the same V-gene: all 20 top KA-Search hits are IGHV3-48\*03, at 94.2–95.0 % whole-domain amino-acid identity to the query. They are naive/unsorted IgM B-cell sequences from five human repertoire studies (15 of 20 from Soto et al., 2019), each closer to germline (98–100 % V-identity) than the query itself, and all differ from it mainly in CDR-H3 while sharing the IGHJ6-derived YYYGMDV tail.

## What I ran
- `execute_anarci_number` — query VH, IMGT numbering. Took the V-gene call **IGHV3-48\*03 (0.959)**, plus J = IGHJ6\*01 and CDR3 = VGGTVIYYYGMDV; chain confirmed Heavy/human, quality GOOD.
- `execute_run_kasearch` — `chain='Heavy'`, `regions=['whole']`, `length_matched=[False]`, `keep_best_n=20`, `species='Any'`, `database=tiny` (10M, human heavy only), `n_jobs=4`. Took the 20 top hits, whole-domain identity **0.9417–0.95**, each with its OAS `v_call` (all IGHV3-48\*03) and study metadata.
- `execute_anarci_number` — re-run on each hit's `sequence_alignment_aa` to derive its V-gene independently of the deposited annotation. Took **20/20 = IGHV3-48\*03**, agreeing with OAS's `v_call` in every case; hit V-identities 0.98–1.00.

## Limits
- Searched the **tiny** database: 10M sequences, **human heavy chains only**. `species='Any'` is inert there, so this says nothing about non-human IGHV3-48 relatives, and the hit list is not the closest match in OAS overall — the `small` (86M) or `full` (2.4B) database would be the escalation.
- Identity is whole-domain, so it is dominated by framework and CDR1/2; it is not a claim of shared binding. The top hit's CDR-H3 (VGGDYYYYGMDV) differs from the query's in length and composition, and these hits are naive/IgM repertoire reads with no antigen assignment.
- The V-gene agreement is between ANARCI and OAS's own IgBLAST-derived `v_call` — two annotations of the same sequences, not an experimental confirmation. Allele-level calls (\*03) are the least robust part of that.
- 15 of 20 hits come from a single study, so the apparent abundance of relatives reflects that repertoire's sampling depth, not population frequency.
