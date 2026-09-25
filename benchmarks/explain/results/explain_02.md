## Answer

TAP returns four green flags and one amber: PSH (patches of surface hydrophobicity) scores 95.7501 and flags amber because it sits *below* the green floor, not above it — the CDR vicinity of this Fv is unusually hydrophilic for a clinical-stage therapeutic rather than unusually sticky. The driver is a small, polar/charged-dominated CDR surface: total CDR length is only 43 residues with a 9-residue CDRH3, the CDR vicinity covers 874.0 Å² of 2565.67 Å² total accessible surface, and 32.43% of CDR residues are charged, so there is little contiguous exposed hydrophobic area to form a patch. The margin matters more than the flag colour — 95.7501 clears TAP's red cutoff of 95.72 by 0.03, so this result is effectively on the red boundary.

## What I ran

- `execute_run_tap(heavy=…, light=…, ncores=4)`, single-antibody mode, default thresholds, ABodyBuilder2 model built internally — took the five flags and their values: PSH 95.7501 (amber), Total CDR Length 43 (green), PPC 0.0416 (green), PNC 0.2016 (green), SFvCSP 0.0 (green).
- Read the run's own `Fv1_TAP.log` and `TAP_Results_SingleSeqEntry_Fv1.json` — confirmed `Patch CDR Surface Hydrophobicity score is: 95.750100 (AMBER flag)` and took the supporting fields (CDR strings, `Proportion Charged CDR Residues` 0.3243, `CDR_Vicinity_Accessible_Surface_Area` 874.0, `Linear_Charge_HCDR` −46.83).
- Read `get_flags()` in `/sabdab-sabpred/web/sabpred/tap_functions.py` inside `sabbox.sif` — took the flag boundaries TAP applies: PSH red below 95.72 or above 207.09, green between 110.71 and 168.82; CDR length green between 43 and 54.

## Limits

- **The amber is one-sided and near-red.** A 0.03 margin is smaller than the uncertainty in the underlying predicted structure. TAP's PSH is computed on an ABodyBuilder2 model, not an experimental one, so a different model of the same sequence could plausibly land this in red. Do not report it as a settled amber.
- **Total CDR Length is green by one residue** (43; the green band starts above 42). It is not a comfortable pass either.
- **No per-CDR decomposition.** TAP returns one patch score over the whole CDR vicinity, so I can attribute the low value to the CDR surface collectively but cannot rank which loop contributes most.
- **Low PSH is not itself a defect.** It indicates low hydrophobic-patch-driven aggregation and non-specific-binding risk; TAP flags it only as atypical versus approved therapeutics.
- **Out of scope for this output:** affinity or binding, humanness/immunogenicity, sequence liability motifs, thermostability, expression. None were run and none can be inferred from these numbers.
