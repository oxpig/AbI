## Answer

The NG deamidation motif sits at IMGT 62–63, inside CDR-H2 (`IIGYNGDT`), and I removed it with the single isosteric substitution **N62Q**, giving `IIGYQGDT`:

`QVQLVQSGPEVKKPGASVKVSCKASGYNFNSYGISWVRQAPGQGLEWVGWIIGYQGDTNYAQNLQGRVTMTIDTSTTTAYMELTSLRSDDTAIYYCARDRVSYSSPSIGSWGQGTLVTVSS`

Re-scanning the mutant drops the liability count from 7 to 6 with the NG gone and no new liability introduced; CDR-H1 and CDR-H3 are byte-identical to the parental and the chain length is unchanged. `G63A` (`IIGYNADT`) is an equally tool-endorsed fallback, verified to the same standard.

## What I ran

- `execute_anarci_number` (parental VH) — chain_type `H`, human, `IGHV1-18*01`, quality GOOD; **took CDR2 = `IIGYNGDT`**, which places the NG inside CDR-H2.
- `execute_check_liabilities` (parental) — **took `Asn deamidation`, motif `NG`, IMGT positions [62, 63]**; total 7 liabilities (4× Trp oxidation, 2× Asn deamidation, 1× Asp isomerization).
- `execute_suggest_liability_fixes` (parental) — **took the two candidates, `N62Q` (isosteric) and `G63A`, both labelled risk "moderate — CDR mutation may affect binding"**.
- `execute_mutate_sequence` (parental, `mutations="N62Q"`) — **took the mutated sequence**; same call with `"G63A"` for the fallback.
- `execute_check_liabilities` (both mutants) — **took total_liabilities = 6 and `Asn deamidation` count = 1 (only `NS` at 35–36 remains)**.
- `execute_anarci_number` (both mutants) — **took CDR2 = `IIGYQGDT` / `IIGYNADT`** with CDR1 and CDR3 unchanged, confirming no numbering shift.

## Limits

- **The edit is in a CDR, so binding is at risk.** Both candidates carry the tool's own "moderate — CDR mutation may affect binding" label. Nothing here measures affinity; this needs experimental confirmation.
- **No structural check was run.** The paratope check (`predict_structure` + `run_paragraph`) was declined, so I cannot say whether position 62 is an antigen-contact residue. It would have needed an invented partner light chain in any case, since only a heavy chain was supplied.
- **No canonical-form check.** `run_scalop` before/after was declined, so loop-conformation preservation is unverified — the evidence for "nothing else broke" is sequence-level only.
- **The choice between N62Q and G63A is mine, not a tool's** — the tool scored them equal. I broke the tie on isostericity, reasoning that G63A adds a methyl where a Gly may supply backbone flexibility.
- **Other liabilities remain and were out of scope:** `NS` (35–36), `DT` (64–65) and four oxidation-prone Trp. The chain still scores "High risk" overall.
