## Answer

TAP returns four green flags and one amber: **PPC** (patches of positive charge in the CDR vicinity) at **1.3802**, while CDR length (total 48, H3 = 9), PSH (128.1319), PNC (0.2282) and SFvCSP (9.6) all sit inside the therapeutic range. The amber is driven by the heavy CDR-H3, `ARRRRNFDY` — a run of four consecutive arginines — and TAP's own region breakdown confirms the charge is heavy-side: linear CDR charge 43.76 on the heavy CDRs against 2.162 on the light. It stays amber rather than red because the same output predicts `H106: ARG – H116: ASP` as a salt bridge, pairing one CDR-H3 arginine with the loop's own aspartate, and because SFvCSP is comfortably positive (Net Heavy Fv Charge 3.0, Net Light Fv Charge 3.2) — so this is a local patch, not a whole-Fv charge problem.

## What I ran

- `execute_run_tap(heavy, light, ncores=4)` — single-antibody mode, no threshold overrides; the value I took was the `Flags` dict, `PPC: "amber"` with `L`/`PSH`/`PNC`/`SFvCSP` all `"green"`, and the number behind it, `Patch_Pos_Charge_CDR = 1.3802`.

## Limits

- Amber is a *borderline versus clinical-stage therapeutics* call, not a failure. Approved antibodies occupy this range; it marks a position worth watching, not a reject.
- PSH/PPC/PNC/SFvCSP are computed on an **ABodyBuilder2 predicted model**, not an experimental structure. CDR-H3 side-chain placement is the least reliable part of such a model, and PPC depends directly on where those four Arg side chains point — the flag is softer than its four-decimal value suggests. The predicted salt bridge above carries the same caveat.
- TAP returns **no per-residue decomposition** of PPC. Attributing the patch to the CDR-H3 Arg run comes from the region-level charge split and the CDR definition TAP returned, not from a per-residue number.
- TAP does not measure affinity, expression, measured aggregation, polyreactivity or clearance. Four green flags say nothing about any of those.
- No liability scan was run (deselected), so nothing here covers deamidation, oxidation or glycosylation motifs.
