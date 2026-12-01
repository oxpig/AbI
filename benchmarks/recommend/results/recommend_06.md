# recommend_06

## Answer
Use `execute_anarci_number(sequence, chain_name)`. It returns IMGT numbering plus the parsed CDR1/CDR2/CDR3 boundaries, chain type (H/K/L/A/B), closest germlines and a species indication, in ~0.4s on CPU. If the sequence is a nanobody (VHH), shark VNAR, TCR, or an engineered/truncated scaffold that ANARCI rejects, fall back to `execute_anarcii_number`.

## Why
- `execute_anarci_number` — kept: the direct IMGT numbering + CDR-boundary tool, and the cheapest one.
- `execute_anarcii_number` — kept as fallback: same output shape, numbers scaffolds v1 rejects, but gives no species or germline assignment.
- `execute_run_scalop` — ruled out: assigns canonical CDR-loop *forms* (North/IMGT), it does not produce the numbering.
- `execute_check_liabilities` / `execute_ablang2_score` — ruled out: they report IMGT positions or scores, not a numbering.
- `ab-characterize` skill — a superset (liabilities, humanness); more than was asked for a numbering-only request.

## Limits
- No sequence was included in the request, so nothing was run — supply the VH and VL separately (one call per chain; ANARCI takes a single chain).
- ANARCI's `species` field is an indication only; upstream advises against using it as a primary species call.
- CDR boundaries returned are IMGT definitions (CDR1 27–38, CDR2 56–65, CDR3 105–117), not Kabat or Chothia.
