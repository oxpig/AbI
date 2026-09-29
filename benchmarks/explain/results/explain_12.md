# explain_12 — AntiFold CDR-H3 redesign on ab_r.pdb

## Answer

AntiFold redesigned CDR-H3 (IMGT 105–117, parental `ARGAVYYYYYYMDV`) into 10 samples — only 4 distinct — all sharing G107A, A108G, V109I and none touching a residue outside the loop. The per-position output is two different quantities: the 20 per-amino-acid columns in `ab_r_HL.csv` are natural-log likelihoods conditioned on the backbone, so Y110's `-3.7178` means the model puts 2.4% of its mass on the residue actually there while backing A at 31%; `perplexity` (returned identically as `position_tolerance`) is exp(Shannon entropy) of that same 20-way distribution — the effective number of amino acids the site would accept, 1.0 = fully determined. The two are independent: H1 is a *confident disagreement* (tolerance only 1.578, yet p(observed Q) = 0.0023), whereas H111 is genuinely permissive at 10.795.

## What I ran

- `execute_run_antifold(pdb_file="assets/ab_r.pdb", regions="CDRH3", temperature=0.2, num_sequences=10)`, seed omitted → returned `seed=1036658378`. Took design `score` 0.2967–0.3227 (parental 0.1135), `global_score` 0.0809–0.0836, `seq_recovery` 0.978–0.983, `mutations` 4–5.
- Parsed the returned `csv_file`. `position_tolerance` is identical to the CSV `perplexity` column (0 of 229 rows differ), and perplexity matched exp(entropy) at every position checked — not exp(NLL of the observed residue) (H111: 10.795 vs 3.926). Mean NLL of the parental's own residues across all 229 positions = 0.1135, exactly its reported `score`/`global_score`: so these scores are mean negative log-likelihood, lower = better fit. `score` covers only the 14 redesigned positions (parental loop = 0.9973), `global_score` the whole Fv. CDR-H3 mean tolerance 4.208 vs 1.113 for heavy framework.
- `execute_anarci_number` on the VH: human, `IGHV1-69*01` and `IGHJ6*03` both at 1.0 identity, CDR3 `ARGAVYYYYYYMDV`.

## Limits

- These are likelihoods under one backbone, not affinity or stability. The designs beating the parental globally (0.081 vs 0.114) only means AntiFold finds them more typical sequences for this fold.
- The CSV is conditioned on the parental sequence as well as its structure, so it cannot rank the designs: sample 2's loop reads 0.4639 off that table but AntiFold reports 0.2967 after rescoring its own sequence.
- Every mutated position (107–110) is among the five most tolerant sites in the whole Fv and sits at the loop apex. No paratope, TAP or canonical-form check was run, so nothing here says binding survives — Core Principle #1 applies.
- At `temperature=0.2` the sampler converged (4 distinct of 10); these are not 10 independent solutions.
