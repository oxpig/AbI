# recommend_12

## Answer
Use `execute_run_scalop` — it is the only tool here that assigns canonical forms to CDR loops. Pass the light-chain variable sequence (or `VH/VL` joined by `/`) and read the L1 assignment from the returned canonical-form dict. The label comes back in the `L1-<length>-<cluster>` form, e.g. `L1-11-A`.

## Why
- `execute_run_scalop` — kept: purpose-built canonical-form assignment for CDR loops, CPU-only, ~0.6 s.
- `execute_anarci_number` / `execute_anarcii_number` — ruled out: they number the chain and delimit the CDRs, but report no canonical class.
- `execute_predict_structure` + `execute_run_itsflexible` — ruled out: give a 3D model and loop flexibility, not a canonical cluster label.
- `execute_run_space2` — ruled out: clusters a set of antibodies by structural similarity; it needs a population and yields ad-hoc clusters, not canonical classes.

## Limits
- SCALOP defaults to `scheme='imgt'`, `definition='north'`; the label is only comparable with other North/IMGT assignments, not Chothia canonical classes.
- Needs the full VL variable domain — a bare CDR-L1 loop will not number and will fail.
- Unusual loop lengths can return no assignment; treat a missing L1 entry as "no canonical class", not as an error.
