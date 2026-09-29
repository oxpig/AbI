## Answer

Both sequences are valid antibody V domains, both are complete, and both are human. Sequence 1 numbers as a heavy chain and sequence 2 as a kappa light chain, matching the labels they were given, and each numbers across its full IMGT span with no truncation at either end. Nothing needed fixing, so nothing was changed.

## What I ran

- `execute_anarcii_number` on sequence 1 (`seq_type="unknown"`, `mode="accuracy"`) — chain_type `H`, score 30.56, IMGT span 1–128, 119 of 119 residues numbered, `sequence_quality` GOOD.
- `execute_anarcii_number` on sequence 2 (same parameters) — chain_type `K` (kappa light), score 30.35, IMGT span 1–127, 108 of 108 residues numbered, `sequence_quality` GOOD.
- `execute_humatch_classify` on the pair (single mode) — CNN_H 1.0, CNN_L 1.0, CNN_P 0.999, top V-genes `hv1` (heavy) and `kv3` (light).

## Limits

- Humanness rests on Humatch alone; Hu-mAb, the usual second signal, was deselected for this run. CNN_H and CNN_L are both saturated at 1.0, so the call is unambiguous at the classifier level, but it is one signal rather than two agreeing ones.
- ANARCI was deselected, so there is no germline assignment and no species HMM call. Humatch's V-gene families are the only germline-level evidence here, and a CNN humanness score is not a germline-identity measure — a handful of non-germline framework residues would not necessarily depress it.
- No developability assessment was run: no liability-motif scan, no TAP, no free-cysteine audit. "Valid" here means a correctly formed, complete, human V domain — not developable, stable, or expressible.
- ANARCII's `H` call covers a conventional VH and a single-domain VHH/VNAR alike. Pairing with a kappa light is what makes conventional VH the natural reading; I did not run the `seq_type="vhh"` confirmation.
