## Answer

`check_liabilities` flagged **10 liability motifs across 6 classes** on this heavy chain and returned the overall assessment *"High risk - consider optimization"*. The dominant finding is an **N-linked glycosylation sequon (NSS) inside CDR-H3 at IMGT 111**, which also accounts for one of the two Asn-deamidation hits; the remaining flags are 4 tryptophan-oxidation sites (IMGT 41, 52, 114, 118), an Asp-isomerization DS at IMGT 107-108, a DP fragmentation site at IMGT 116-117, and an N-terminal glutamate. The tool needed no scientific parameters — it takes only the sequence and a cosmetic chain label.

## What I ran

- `execute_check_liabilities` — `sequence=<the supplied VH>`, `chain_name="VH"`; took `total_liabilities=10`, the per-class `motifs_found` with IMGT positions, and `assessment="High risk - consider optimization"`.

## Limits

- **The count of 10 overstates actionable risk.** Trp at IMGT 41 and IMGT 118 are the conserved framework tryptophans (the FR2 W and the W of the WGQG J-region motif). They are structurally required and are not mutable targets, so treating all 4 Trp hits as equivalent liabilities would be wrong.
- **This is pure motif matching, not a structural or empirical assessment.** The tool scans the primary sequence for known chemical-liability patterns; it does not model solvent exposure, local flexibility, or actual degradation rates. A buried motif and a fully exposed CDR motif score identically. Ranking these by real risk requires a structure (`predict_structure`) and/or `run_tap`.
- **The repeated IMGT numbers in the glycosylation hit (`[111, 111, 111]`) are a numbering artifact**, not three separate sites — CDR-H3 insertion codes (111, 111A, 111B …) collapse to the base position in the returned list. It is one NSS sequon. The same collapse appears in the second Asn-deamidation entry.
- **No fixes were computed.** `suggest_liability_fixes` was not run (outside the approved plan), so no mutation candidates or their risk ratings are reported here.
- **The chain was not independently verified as an antibody VH.** I did not run `anarci_number`, so the region assignments above (CDR-H3, FR2) are read off the tool's own IMGT positions rather than confirmed by separate numbering.
