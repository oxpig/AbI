# operate_20

## Answer

AntiFold is an inverse-folding model: given an antibody's backbone structure it proposes amino-acid sequences predicted to fold into that same backbone, scoring each by per-residue log-likelihood (lower = better). It ran successfully on `ab1.pdb` (chains H/L), returning 10 CDR-redesigned variants at `temperature=0.2` with scores 0.3014–0.3107, sequence recovery 92.4–93.3%, and 15–17 mutations versus the parental. I chose AntiFold's documented defaults throughout, because the request was to run the tool rather than to hit a stated redesign objective.

## What I ran

- `execute_run_antifold` — `pdb_file=assets/ab1.pdb`, `temperature=0.2`, `regions="CDR1 CDR2 CDR3"`, `num_sequences=10`, `seed` omitted (fresh). Took: best design at score 0.3014 / global_score 0.4384 / seq_recovery 0.9238 / 17 mutations; run seed 1302495024.

## Limits

- **Only 7 of the 10 returned sequences are distinct.** Samples 1/7/8 are one identical sequence and 3/5 another. `num_sequences=10` buys 10 draws, not 10 designs — over-generate if a diverse pool is the goal.
- **The scores are AntiFold's own structure-conditioned likelihoods, not predictions of affinity, stability, or developability.** A better score means "more consistent with this backbone", nothing more. None of these variants was screened for binding, liabilities, humanness, or TAP.
- **All three CDRs were redesigned, including CDR-H3**, which dominates antigen contact. At 15–17 mutations these are not conservative variants, and binding is at material risk. Restricting `regions` to framework or to CDR1/CDR2 would be the binding-safe choice.
- **The input is an ABodyBuilder2 model refined with OpenMM, not an experimental structure.** Inverse folding conditions entirely on the backbone, so it inherits that model's error — worst in CDR-H3, exactly where it is redesigning.
- **Seed caveat:** the parental FASTA record prints `seed=42`, which is AntiFold's inert upstream flag and does *not* reproduce the run. The reproducibility handle is the wrapper-returned seed, **1302495024**.
- The parental record's score (0.6876) is computed over the whole sequence, whereas each design reports a region-restricted `score` plus a whole-sequence `global_score` (0.4384–0.4402). Compare parental against `global_score`, not against `score`.
