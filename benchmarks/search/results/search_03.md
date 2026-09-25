# search_03

## Answer

No — nothing in human repertoires is close to this chain. The best genuinely human whole-V hit in OAS is only **60.7%** identity (IGHV4-59*08, Soto et al. 2019), and the closest human CDR3 of the same length is **62.5%** identical; by contrast a mouse-repertoire control returns **87.7%** identity on the same query, from the query's own germline (IGHV2-6*01). The apparent 81.1% "human" top hit is an artifact: that hit and the 322 next-best human-labelled hits all come from one OAS study (Bender et al. 2020) and number as *mouse* IGHV2-6*01 — ANARCI matches the top hit's V gene at 100% mouse germline identity.

## What I ran

- `execute_anarci_number` on the query — mouse heavy chain, V gene mouse IGHV2-6*01 (87.6%), J IGHJ3*01, CDR-H3 16 aa.
- `execute_run_kasearch` — human DB `oasdb_tiny_20230111`, `chain="Heavy"`, `regions=["whole"]`, `length_matched=[False]`, `keep_best_n=10` → top identity **0.8115**.
- `execute_run_kasearch` — same DB, `regions=["cdrs"]`, `length_matched=[False]`, `keep_best_n=10` → top identity **0.6452** (all from the same suspect study).
- `execute_run_kasearch` — same DB, `regions=["cdr3"]`, `length_matched=[True]`, `keep_best_n=10` → top identity **0.6250**, a real human IGHV3-66*01 sequence.
- `execute_run_kasearch` — `oasdb_small_20230111`, `species="Human"`, `regions=["whole"]`, `keep_best_n=25` → all 25 hits Bender et al. 2020, V-germline identity 66.9–69.4%.
- `execute_run_kasearch` — same, `keep_best_n=1500` → 322 Bender hits spanning identity 0.6148–0.8115; best non-Bender hit **0.6066**.
- `execute_run_kasearch` — `oasdb_small_20230111`, `species="Mouse"`, `regions=["whole"]`, `keep_best_n=10` → top identity **0.8770**, mouse IGHV2-6*01 (control).
- `execute_anarci_number` on the top human-labelled hit — returned species mouse, IGHV2-6*01 at germline identity 1.0.

## Limits

- Searched the 86M-sequence `small` OAS mirror, not the 2.4B full database; a closer human hit there is not excluded, though the 61% ceiling across 1178 genuine human hits makes a large jump unlikely.
- Heavy chain only — no light chain was supplied, so nothing here speaks to the pair.
- The Bender et al. 2020 exclusion is my call based on ANARCI numbering and 67–69% V-germline identity, not an OAS-side annotation; the 81.1% figure is what the tool returned unfiltered.
- Sequence identity is not a binding or structural claim, and low human identity does not by itself predict immunogenicity or block humanization.
