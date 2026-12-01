# validate_04

## Answer

Both sequences are genuine human antibody V domains, correctly labelled — the first numbers as a heavy chain, the second as a kappa light chain — but both are truncated, each missing the first 14 residues of framework 1. The damage is framework-only, so it was repairable: restoring 14 residues per chain returns both to a complete domain numbering from IMGT 1 with all six CDRs untouched, at exact identity to their assigned germlines (IGHV1-46*01, IGKV1-12*01) and a paired humanness of CNN_P 1.0.

Fixed VH: QVQLVQSGAEVKKPGASVKVSCKASGYTFTSYYMHWVRQAPGQGLEWMGIINPSGGSTSYAQKFQGRVTMTRDTSTSTVYMELSSLRSEDTAVYYCARGSMIVVPFPLDAFDIWGQGTMVTVSS

Fixed VL: DIQMTQSPSSVSASVGDRVTITCRASQGISSWLAWYQQKPGKAPKLLIYAASSLQSGVPSRFSGSGSGTDFTLTISSLQPEDFATYYCQQANSFPVTFGQGTRLEIK

## What I ran

- `execute_anarci_number` on each input chain — seq1: chain_type H, species human, IGHV1-46*01 (0.857), first IMGT position 16, `sequence_quality=INCOMPLETE`; seq2: chain_type K, human, IGKV1-12*01 (0.848), first IMGT position 15, `INCOMPLETE`. Both flagged "missing part of FR1"; no CDR affected.
- `execute_anarcii_number` on each input chain, `seq_type="unknown"` — independent confirmation of the same boundaries (16–128 and 15–127) and the same H / K calls, ruling out a numbering artefact. Returns no species.
- `execute_ablang_restore`, AbLang v1, `chain_type="heavy"`/`"light"`, missing residues marked as leading `*`, mask width swept k=12–16 — k=14 was the only width for either chain that renumbered from IMGT 1 at V-gene identity 1.000 (k=12/13 started at IMGT 3/2; k=15/16 dropped to 0.898–0.967).
- `execute_anarci_number` on both restored chains — `sequence_quality=GOOD`, IMGT 1–128 and 1–127, identity 1.0 to IGHV1-46*01 / IGKV1-12*01, all six CDRs byte-identical to the input.
- `execute_humatch_classify` on the repaired pair, no `target_gene` forcing — CNN_H 0.995, CNN_L 1.0, CNN_P 1.0, V-genes hv1 / kv1.

## Limits

- The 14 restored residues per chain are model predictions of germline framework, not recovered data. They are the canonical FR1 for these V-genes and carry no CDR, but if the real construct had an engineered N-terminus, that difference is now overwritten.
- Humanness rests on Humatch alone. Hu-mAb, the independent second signal, was deselected for this run, so the "human" call is one tool's read plus ANARCI's germline assignment.
- V-gene identity of 1.000 means the V segment is unmutated germline, so no tool here distinguishes a natural human antibody from a synthetic library construct built on a human germline scaffold.
- No developability, liability, or structural assessment was run — this answers validity, repair, and provenance only.
