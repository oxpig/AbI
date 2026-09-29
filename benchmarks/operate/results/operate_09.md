# operate_09

## Answer

TAP ran cleanly on the pair and returned four green flags — L (total CDR length 45, H3 length 11), PSH, PPC and PNC — and one amber flag, SFvCSP at -8.0. The amber comes from charge asymmetry across the two chains: net Fv charge is -4.0 on the heavy chain and +2.0 on the light, and TAP's structural Fv charge symmetry parameter is the product of those two, so opposite signs give a negative value that sits outside the therapeutic reference range. Nothing else on this Fv is flagged: CDR-vicinity hydrophobic and charge patches (Patch_Hydrophob_CDR 111.30, Patch_Pos_Charge_CDR 0.0, Patch_Neg_Charge_CDR 0.862) all fall inside the green band.

## What I ran

- `execute_run_tap` — single mode (`heavy` + `light` as supplied, `antibodies=None`, `ncores=4`, default thresholds); took the `Flags` dict and the charge block from `tap_results["Fv1"]`: four green, `SFvCSP` amber at -8.0.

TAP (Therapeutic Antibody Profiler, Raybould et al. 2019) builds an ABodyBuilder2 model of the Fv and computes five developability descriptors on it — CDR length, patches of surface hydrophobicity, patches of positive and of negative charge in the CDR vicinity, and Fv charge symmetry — then colours each against the distribution of clinical-stage therapeutic antibodies: green inside the bulk, amber in the tail, red beyond it.

Parameter choices: `antibodies=None` selects single-pair mode, keyed `"Fv1"` — batch mode only amortises container start across many antibodies and buys nothing for one pair. `ncores=4` matches this machine's core count and is the tool's default (`min(cpu_count, 4)`). I kept default thresholds deliberately: they encode TAP's therapeutic reference distributions, and overriding them would make the colours incomparable. Sequences were passed byte-for-byte, with no trimming or renumbering.

## Limits

- The metrics are computed on a predicted ABodyBuilder2 model, not an experimental structure. I did not run `predict_structure`, so I have no model-confidence number for this Fv; the patch values inherit whatever error the model carries, particularly around CDR-H3.
- Amber is a tail-of-distribution warning, not a failure. Approved therapeutics sit in amber bands, so SFvCSP = -8.0 is a flag to weigh, not a disqualification.
- One Fv, no comparator and no parental run, so nothing here says whether -8.0 is better or worse than a related candidate.
- TAP covers these five descriptors only. No sequence-liability scan, humanness score or aggregation prediction was run.
