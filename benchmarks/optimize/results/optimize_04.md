## Answer

Six alternative VH/VL pairs, in `results_optimize_04.csv` (rows 2–7, ranked best-first), differing from the input by 3–29 residues while leaving all six CDRs and every predicted paratope residue byte-identical — so binding to the same antigen should be retained. All six hold the parental's five SCALOP canonical CDR conformations, score Humatch CNN_P 0.995–1.000, and are green on all five TAP metrics, matching the all-green parental. They span three independent generators, from a 3-mutation conservative variant to a light chain rebuilt on a different IGKV germline.

## What I ran

- `execute_anarci_number` — both chains: heavy IGHV3-11*01, light kappa IGKV3-11*01, both human, `sequence_quality` GOOD. Fixed the CDR boundaries used for pinning.
- `execute_predict_structure` — parental Fv, `mean_bfactor` **0.324 Å**; finals 0.311–0.333 Å.
- `execute_run_paragraph` — 22 paratope residues at the 0.734 cutoff. Decisive: heavy IMGT **55** (p=0.87) and **66** (p=0.98) sit in framework, not CDR, so I pinned them on top of the CDRs.
- `execute_ablang2_score` — parental paired pseudo-log-likelihood **-0.5211**; also mask-restore over framework-only positions (10 mask sets).
- `execute_humatch_classify` — parental CNN_P **1.000** (hv3/kv3); finals 0.995–1.000.
- `execute_check_liabilities` — parental **H=7, L=4**; finals H=7, L=4 except two LICHEN lights at L=5.
- `execute_run_scalop` — **H1-13-A / H2-10-B / L1-11-A / L2-8-A / L3-9,10-A**, identical for parental and all 27 candidates.
- `execute_run_antifold` — `regions="FW1 FW2 FW3 FW4"`, `num_sequences=10`, `temperature=0.20` (seed 1549781528) and `0.25` (seed 126049910). All 20 mutated paratope Y55→F; I reverted it.
- `execute_run_lichen` — `n=12`, light CDRs pinned, open V-gene: 12 lights, 12–31 framework mutations.
- `execute_run_tap` — `ncores=16`. Parental all-green; first pick AB01 flagged **PPC amber** and was swapped for AB07 after re-screening.

## Limits

- Binding retention is **inferred**, not measured — from CDR/paratope conservation and unchanged canonical forms. No affinity or docking evidence.
- The paratope is predicted from a **predicted** structure; Paragraph misses would leave a real contact unprotected.
- The two same-family LICHEN candidates (LI11, LI04) add a framework **Met** (oxidation liability, L 4→5), and all four LICHEN lights alter the VH/VL interface and 1–3 Vernier positions — highest binding risk in the set despite green TAP.
- AntiFold converged: its 8 unique solutions lie within 3 residues of each other, so framework diversity here comes mostly from LICHEN.
