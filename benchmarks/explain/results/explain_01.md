## Answer

TAP returns two amber flags — Total CDR Length (L) and Patches of Surface Hydrophobicity (PSH) — with all three charge metrics green (PPC, PNC, SFvCSP). Both ambers trace to one feature: a 17-residue CDR-H3 that is both long and unusually aromatic, pushing total CDR length to 57 and adding three solvent-exposed aromatics to a CDR-vicinity surface that already carries ten more. Nothing is red, so this reads as an aggregation-risk watch item, not a disqualifying liability.

## What I ran

- `execute_run_tap` — single-Fv mode (heavy + light, keyed `Fv1`), `ncores=4`, TAP's own clinical-range thresholds, none overridden. Flags: **L amber, PSH amber, PPC green, PNC green, SFvCSP green**; `Patch_Hydrophob_CDR` = 173.8681, `Total CDR Length` = 57, `H3 Length` = 17, `Patch_Pos_Charge_CDR` = 0.0, `Patch_Neg_Charge_CDR` = 1.1248, `SFvCSP` = -0.9 (Net Heavy Fv -0.9, Net Light Fv +1.0).
- `execute_anarci_number` — both chains, IMGT. Human IGHV3-21\*08 / IGHJ4\*01 paired with lambda IGLV1-40\*01 / IGLJ1\*01, both `sequence_quality: GOOD`; CDR-H3 = `ARDFSGHTAWAGTGFEY`.
- Read `Fv1_ABodyBuilder2_Model_Annotated.pdb` (an artifact of that same TAP run, not a separate tool call) — it marks exactly 68 residues, matching TAP's reported `Number_CDR_Vicinity_Residues` = 68, i.e. the surface PSH integrates over. Thirteen of those 68 are aromatic.

The PSH driver is that aromatic set. CDR-H3 contributes Phe H108, Trp H112B and Tyr H117 (Phe H115 is buried and absent from the vicinity set), flanked by Ala H111B/H112A. It is reinforced by Tyr H37/H38 from CDR-H1, Tyr H63/H66/H67 from CDR-H2, and Tyr L37/L55/L107/L116 plus Leu L112 and Val L114 on the light chain. The charge metrics stay green because the acidic residues are scattered rather than clustered: heavy CDRs are strongly negative in linear terms (`Linear_Charge_HCDR` = -46.49) yet form no negative surface patch.

## Limits

- TAP reports one aggregate PSH number, not per-residue contributions. I can name which residues sit in the patch region but cannot rank how much each contributes, nor state how far into amber PSH sits — TAP returns a flag, not a percentile.
- PSH is computed on a single predicted ABodyBuilder2 model. CDR-H3 at 17 residues is exactly where prediction is least reliable, and a different H3 conformation would redistribute the exposed aromatic surface.
- Amber is a distributional statement against clinical-stage antibodies, not a measurement. This does not predict actual aggregation, expression, or viscosity behaviour — it flags where to look experimentally.
