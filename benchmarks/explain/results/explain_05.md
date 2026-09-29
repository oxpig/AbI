# explain_05

## Answer

TAP returns four green flags and one amber: **SFvCSP = −14.49**. CDR length, surface
hydrophobicity and both charge patches are all in the normal clinical range — the only
concern is inter-domain charge symmetry, driven by an acidic heavy domain (Net Heavy Fv
Charge −6.9) paired with a mildly basic light domain (Net Light Fv Charge +2.1); SFvCSP is
the product of those two, so opposite signs force it negative. The acidity is spread
across all three heavy CDRs rather than concentrated, which is why PNC stays green while
the whole-domain asymmetry still flags.

## What I ran

- `execute_anarci_number` (heavy, then light) — both `is_antibody=true`,
  `sequence_quality=GOOD`; heavy IGHV3-23*01/IGHJ4*01, light lambda IGLV1-47*02/IGLJ2*01.
  Took the CDR boundaries, used to attribute the flag to a region.
- `execute_run_tap` (`heavy` + `light`, `ncores=4`, single mode → results key `Fv1`) —
  Flags: L green, PSH green, PPC green, PNC green, **SFvCSP amber**. Values taken:
  SFvCSP −14.49, Net Heavy Fv Charge −6.9, Net Light Fv Charge +2.1, Total CDR Length 52,
  H3 Length 14, Patch_Neg_Charge_CDR 1.2464, Patch_Neg_Charge_Total 1.6468,
  Linear_Charge_HCDR −132.534 vs Linear_Charge_LCDR +1.829, Proportion Charged Heavy Fv
  Residues 0.4337 vs Light 0.1857, and 6 predicted salt bridges — all six intra-chain
  (H84–H81, H95–H97, L75–L97, L80–L57, L95–L97, L123–L99), none bridging heavy to light.

The heavy/light contrast in `Linear_Charge_HCDR` is where the asymmetry localises: every
heavy CDR is net-negative (CDR-H1 `GFTFSDYD`, CDR-H2 `IDLDSGSI`, CDR-H3 `AKDLHMGPEGPFDY`
each carry two more acidic than basic residues), while the light CDRs are near neutral.

## Limits

- **Amber is a distributional call, not a measurement.** It means the value sits at the
  extreme of the 242 clinical-stage therapeutics TAP compares against (Raybould et al.,
  PNAS 2019) — not outside the range, and not a measured stability or aggregation number.
  No Tm, viscosity or aggregation rate follows from this.
- **The structure is a model.** TAP folds the Fv with ABodyBuilder2 first; the surface and
  charge terms inherit that model's error. A 14-residue CDR-H3 is at the length where loop
  modelling is least reliable, and it carries much of the heavy-chain acidity.
- **Nothing here speaks to binding or immunogenicity.** TAP scores developability only;
  affinity and humanness were not assessed.
- **Liabilities were not scanned** (`check_liabilities` not run, per your request for TAP
  only), so motif-level risks such as deamidation or glycosylation are unaddressed here.
