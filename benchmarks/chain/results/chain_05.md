## Answer

TAP flags exactly one metric — PSH, amber — and it is amber on the **low** side: TAP's log prints 100.740400 as AMBER and 113.838000 as GREEN, so this Fv's CDR-vicinity surface hydrophobicity is unusually *low* for a clinical-stage antibody rather than patchy. A 19-residue Ser-ablation scan found **no** CDR residue whose removal significantly lowers PSH, so no residue can be named the dominant source of the flag; the nine residues with effects above the noise floor all *raise* PSH when substituted. Three of those nine fall in the predicted paratope: CDR-H3 Y107 (0.954), CDR-H3 F109 (0.984) and CDR-L2 Y56 (0.937).

## What I ran

- `execute_anarci_number` — both chains: heavy (IGHV1-46) and kappa (IGKV1D-7-1), quality GOOD; took the IMGT positions of the 19 F/W/Y/L/I/M residues lying inside the CDRs.
- `execute_run_tap` — single mode, `ncores=4`: L, PPC, PNC, SFvCSP green; PSH amber at `Patch_Hydrophob_CDR = 100.7404`.
- `execute_mutate_sequence` — 19 single X→Ser probes at those IMGT positions; 19 built, 0 failed.
- `execute_run_tap` — batch of 20 (19 probes + parental), `ncores=4`: per-probe `Patch_Hydrophob_CDR`, the input to every delta.
- `execute_predict_structure` — parental pair: `chain05_parental.pdb`, `mean_bfactor = 0.281` Å.
- `execute_run_paragraph` — `heavy_chain="H"`, `light_chain="L"`, default cutoff: 22 binding residues out of 67.
- `execute_run_tap` — batch of 6 byte-identical parentals: sd 5.8173, giving a 2-sd threshold of 12.567 on any single-run delta.

## Limits

- TAP is not deterministic on this input. Six identical replicates spanned 95.51–110.59, and the flag itself returned amber five times and **red** once. Read the result as "flagged, borderline", and never compare single TAP runs against each other.
- Each probe was scored once, so its delta conflates the substitution with ABodyBuilder2 re-modelling. Only nine deltas cleared 12.567; the rest are indistinguishable from noise.
- The ablation's reference must be the 6-replicate mean (99.3619). The first batch's parental, 107.4763, was the high outlier of that distribution.
- Paragraph predicts the paratope from an unbound model with no antigen present, so the overlap is a prediction, not evidence of contact.
- The Ser probes are analytical only. None is a proposed variant, and nothing here shows such a substitution would improve developability.
