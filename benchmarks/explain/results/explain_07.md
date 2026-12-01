# explain_07 — CDR-H3 flexibility of ab_q

## Answer

CDR-H3 in `ab_q.pdb` is **rigid**, and both ITsFlexible predictors call it so with high confidence: the loop predictor returns a flexibility score of **0.0087** (high-confidence-rigid band, 0–0.02) and the anchors predictor returns **0.2065** (high-confidence-rigid band, 0–0.34). That means the loop is predicted to sit in one dominant conformation rather than interconverting between several, which is what you would expect from a CDR-H3 this short — ANARCI numbers it as just five residues, `TFIDF` (IMGT 105–117). Practically, a rigid H3 means the paratope is pre-organised: less conformational entropy to pay on binding, and a structure-based model of this loop is more likely to represent the real thing than a floppy one would be.

## What I ran

- `execute_anarci_number` — heavy chain of ab_q; confirmed `is_antibody=true`, `chain_type="H"`, human `IGHV3-48*03`, `sequence_quality="GOOD"`. Value used: **CDR3 = `TFIDF`** (5 residues, IMGT).
- `execute_run_itsflexible` — `pdb_file=ab_q.pdb`, `chain="H"`, `predictor="loop"`, `resi_start=107`, `resi_end=116` (tool-default CDR3 bounds), `ab_chains="HL"`. Value used: **`flexibility_score` = 0.008670311**, `call="rigid"`, `call_confidence="high"`.
- `execute_run_itsflexible` — same PDB, `predictor="anchors"`, `resi_start=105`, `resi_end=118`, `ab_chains="HL"`. Value used: **`flexibility_score` = 0.20647348**, `call="rigid"`, `call_confidence="high"`.

## Limits

- The two scores are **not on a common scale**. 0.0087 and 0.2065 are read against separate FPR/FNR-calibrated bands (loop: rigid < 0.02; anchors: rigid < 0.34). The agreement is in the *call*, not in the numbers.
- The default loop window (IMGT 107–116) physically covers only **two** of this loop's five modelled residues — 108–115 are absent, as IMGT deletes from the middle outward in short H3s. The anchors run (105–118) spans the whole loop plus flanks and agrees, which is what carries the call.
- Input is a single **ABodyBuilder2 model**, not an experimental structure or a conformational ensemble. I did not measure model confidence for this loop, so "rigid" describes the predictor's read of this one model.
- Flexibility is not affinity, stability or developability, and says nothing about the other five CDRs — only CDR-H3 was scored.
