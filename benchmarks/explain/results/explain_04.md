## Answer

TAP passes this Fv on four of five metrics and raises a single amber on **PNC
(Patches of Negative Charge)**, value **4.3729** over the CDR vicinity; total CDR
length (53, H3 = 19), PSH (138.6547), PPC (0.387) and SFvCSP (-1.0) are all green.
The amber is driven by an unusually charge-dense CDR surface — TAP scores
**0.6222 of the 45 CDR residues as charged** — with that charge tipped acidic
(net linear CDR charge **-13.08**). This is an edge-of-distribution signal
relative to clinical-stage antibodies, not a red flag.

## What I ran

- `execute_run_tap(heavy, light, ncores=4)`, default TAP thresholds, on TAP's own
  ABodyBuilder2 model of the Fv. Took the five flags — L green, PSH green, PPC green,
  **PNC amber**, SFvCSP green — and the value behind the amber, `Patch_Neg_Charge_CDR = 4.3729`.
- The same call's charge decomposition located it: linear CDR charge splits
  **-28.26 on the light CDRs against +15.18 on the heavy CDRs**, so the negative
  patch sits mainly on the light-chain side (CDRL1 `EDIYTY`), with the contiguous
  E-D-D acidic stretch of heavy CDR2 (IMGT `IDPEDDST`) contributing. The heavy chain
  is net *positive* across its CDRs because of the CDRH3 arginines, which is why PPC
  stays green while PNC does not — the two opposite-sign patches sit on different
  faces rather than cancelling.

## Limits

- PNC is one aggregate number over the whole CDR vicinity. It does not name the
  residues forming the patch; the per-chain attribution above is read off TAP's
  linear-charge split and CDR composition, not off a per-residue patch map.
- Run on a predicted structure, with no antigen. Patch values inherit
  ABodyBuilder2's CDRH3 modelling error, which is largest exactly where this
  antibody is most unusual (H3 = 19 residues).
- Amber means outlier versus the clinical-stage TAP reference set. It is not a
  measurement of aggregation, viscosity, clearance or affinity, and does not by
  itself justify mutating anything.
- Sequence liabilities (deamidation, oxidation, glycosylation) were not assessed —
  `check_liabilities` was not run. The NG/DS/DG-type motifs visible in these CDRs
  are unscored here.
- ANARCI numbering was skipped at your request, so IMGT positions above come from
  TAP's own region assignment only.
