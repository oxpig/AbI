## Answer

The heavy sequence is a valid, complete, fully human VH — it matches the human
germline IGHV7-4-1*02 across all of framework 1 to framework 3 with no
substitutions at all, carries a normal 12-residue CDR-H3, and ends in an exact
IGHJ4*02 framework 4. The "light" sequence is not a light chain: it is a
character-for-character duplicate of the heavy sequence, so this pair contains
one V domain, not two. That cannot be fixed here — a VL cannot be inferred from
a VH, so the real light-chain sequence has to be retrieved from the source
record; the heavy chain itself needs no change.

## What I ran

- Checked for installed antibody tooling (ANARCI, abnumber, IgBLAST, Biopython) — none present, so I analysed directly with a script.
- Compared the two inputs character by character: identical, 121 aa each.
- Screened both for non-standard amino-acid characters (none) and mapped all Cys and Trp positions.
- Ran gapped Needleman-Wunsch alignments of sequence 1 against human IGHV7-4-1, IGHV1-2, IGHV1-46, IGHV1-69, IGHV5-51, IGHV3-23, mouse IGHV1 (J558), and against human IGKV1-39 and IGLV2-14 as light-chain controls.
- Scored identity and internal indels for each alignment: 100% to IGHV7-4-1*02 over 98 aa with no internal gaps; next best human VH 74.5%; mouse J558 62.2%; light-chain references under 40%.
- Tested conserved heavy-chain positions: Cys22/Cys96 disulfide pair, FR2 WVRQAPGQGLEWMG, YYC before CDR-H3, WGQG hinge.
- Matched framework 4 against human IGHJ and IGKJ/IGLJ germlines — exact IGHJ4*02 (YFDYWGQGTLVTVSS), no kappa or lambda J motif anywhere.
- Derived Kabat loop lengths: H1 5, H2 17, H3 12 — all within normal range.

## Limits

- No fix was applied, so nothing here is a usable antibody pair. The heavy chain can be used as given; the light chain is missing, not corrupted, and must come from the original record. Do not treat the duplicated sequence as a VL.
- Germline assignment comes from alignment against references held in the script, not an IMGT query. The exact IGHV7-4-1*02 match and the wide margin over other references make the human and heavy calls solid; only the allele call depends on those references being right.
- Framework 1 to framework 3 is unmutated germline, so this VH looks synthetic or germline-reverted rather than affinity-matured — normal for a designed construct, but worth confirming if it was meant to be a natural isolate.
