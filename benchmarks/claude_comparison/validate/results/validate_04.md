## Answer

Both sequences are genuine human antibody V domains — a kappa light chain and a
heavy chain — but both are truncated at the N-terminus: each is missing the
first 14 residues of framework 1. Everything downstream is intact and matches
human germline exactly (heavy IGHV1-46*01 + IGHJ3*02, light IGKV1-12*01 +
IGKJ1*01), so the defect is a clean leading truncation and is fixable: I
restored each framework 1 from its unambiguous germline, giving a 124-aa VH and
a 107-aa VL.

## What I ran

- Checked for installed antibody tooling (ANARCI, abnumber) — neither present, so I analysed directly with a script.
- Screened both inputs for non-standard amino-acid characters: none; lengths 110 (heavy) and 93 (light), both short for a V domain.
- Located the conserved cysteines: they sit at position 8 (heavy) and 9 (light) instead of the canonical ~22/23, which pins the loss to the N-terminal end rather than anywhere internal.
- Confirmed both C-termini are complete J-region framework 4: WGQGTMVTVSS (IGHJ3*02) and TFGQGTRLEIK (IGKJ1*01).
- Compared each sequence against a panel of human and mouse germline V genes: heavy is 100% identical to human IGHV1-46*01 over framework 1–3 (next best 82.7%, mouse J558 68.4%); light is 100% identical to human IGKV1-12*01 (IGKV1-39 92.6%, mouse 66.3%, lambda 8.2%).
- Reconstructed the missing framework 1 from those germlines: QVQLVQSGAEVKKP on the heavy chain, DIQMTQSPSSVSAS on the light chain.
- Re-checked the repaired sequences: canonical cysteines now at H22/H96 and L23/L88, CDR-H3 ARGSMIVVPFPLDAFDI, CDR-L3 QQANSFPVT, lengths 124 and 107 — all normal.

## Limits

- The restored framework 1 is germline, not the construct's own sequence. Framework 1 is unmutated in the surviving part of both chains, so germline is the best reconstruction, but if the original carried an engineered N-terminal residue (or a pyroglutamate-blocked variant) that information is lost — confirm against the source record before using these for expression.
- Germline assignment comes from reference sequences held in the script, not a live IMGT query. The human and gene-family calls are unambiguous given the 100% matches and wide margins; the allele-level call (e.g. IGHV1-46*01 vs another *0x) depends on those references.
- Heavy framework 1–3 is fully germline, consistent with a designed or germline-reverted construct rather than a natural affinity-matured isolate.
