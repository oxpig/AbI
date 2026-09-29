## Answer

Humatch humanised the pair with 22 framework-only substitutions (9 in VH, 13 in VL), raising paired humanness CNN_P from 0.0 to 0.963 (CNN_H 0.008 → 0.961, CNN_L 0.0 → 0.997). Developability did not regress: TAP returns green on all five metrics for the humanised pair exactly as it does for the parental, and sequence liabilities went down rather than up (VH 7 → 6, VL 3 → 3). The one thing to watch is that two TAP metrics moved toward the unfavourable end of their ranges while staying green — PSH 118.75 → 136.16 and SFvCSP 6.0 → 3.0.

## What I ran

- `execute_anarci_number`, each chain separately — both `is_antibody=true`, types H and K, closest germlines mouse IGHV9-3-1*01 (0.969) and mouse IGKV6-32*01 (0.967); took the six CDR strings and the murine calls that justified humanising.
- `execute_humatch_classify`, parental pair — took CNN_P = 0.0 (CNN_H 0.008, CNN_L 0.0) as the baseline the humanised score is measured against.
- `execute_humatch_humanise`, same pair, `target_gene_H=None` and `target_gene_L=None` so Humatch chose its own V-gene family — took the humanised chains, VH `QIQLVQSGPELKKPGETVKISCKASGYTFTNYGMNWVRQAPGKGLKIMAWINTYTGEPTYAQGFTGRFVFSLDTSASTASLQISNLKNEDTAVYFCARIGDSSPSDYWGQGTTLTVSS` and VL `DIVMTQSPKFLLVSLGDRATITCKSSQSVSNDVVWYQQKPGQPPKLLIYYASNRYTGVPDRFQGSGSGTDFTLTISTLQAEDVAVYFCQQDYTSPWTFGGGTKLEIK`, at CNN_P = 0.963 and 22 edits.
- `execute_check_liabilities`, all four chains — took parental 7/3 versus humanised 6/3; the single motif that disappeared is Trp oxidation at IMGT 52, and both CDR-resident motifs (Asn deamidation `NT` at 57–58, Asp isomerization `DS` at 109–110) survive untouched.
- `execute_run_tap`, batch `antibodies=[parental, humanised]` with `ncores=4` so both are scored under identical settings — took five green flags for each: L 45/45, PSH 118.75/136.16, PPC 0.0/0.0, PNC 0.2591/0.2833, SFvCSP 6.0/3.0.

## Limits

- Humanness rests on Humatch alone; the Hu-mAb second opinion was deselected, so no independent per-V-gene threshold check backs it.
- CDR preservation was not re-verified by numbering. The ANARCI re-check was deselected; that all six parental CDR strings appear verbatim in the humanised chains is my own string comparison, not a tool result.
- The removed Trp-52 liability is at a Vernier position by the project's own list, so this developability gain has an unmeasured route to affecting CDR conformation and binding.
- TAP scores an ABodyBuilder2 model, not a structure, and I did not obtain a model-confidence value for either pair.
- Nothing here measures antigen binding, affinity, expression, or real immunogenicity — "did not break developability" means computational flags and motif counts only.
