## Answer

Use `execute_anarcii_number`. ANARCII is the alignment-free ML successor to ANARCI and numbers exactly the classes v1 rejects — nanobodies, shark VNARs, TCRs, and truncated/engineered scaffolds. Run it first with the default `seq_type="unknown"`, then re-run with `seq_type="vnar"` to confirm the assignment.

## Why

- `execute_anarcii_number` — kept: purpose-built for non-conventional domains including VNARs; this is the documented fallback when ANARCI fails.
- `execute_anarci_number` — ruled out: it is the tool that already failed; its HMM germline library has no VNAR models.
- `execute_run_scalop` — ruled out: CDR canonical-form assignment for conventional antibodies, and it depends on successful numbering upstream.
- `execute_run_kasearch` — ruled out: OAS similarity search, not numbering; OAS is conventional VH/VL repertoire data.

## Limits

- ANARCII returns no species and no germline assignment — if you need those, ANARCI is the only source and it will not deliver them for a VNAR.
- A VNAR numbers as `chain_type "H"`, indistinguishable from a conventional VH; the `note` field flags this. The `seq_type="vnar"` re-run is what disambiguates.
- Failure is in-band: `success=True` with `is_antibody=False` and `chain_type=None` — check `message`, don't assume success from `success`.
- Forcing the wrong `seq_type` yields a confident but spurious chain type, so don't guess the class.
