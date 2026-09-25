## Answer

`check_liabilities` reports **5 liability motifs** and an overall assessment of
**"Moderate risk"**, but only one deserves engineering attention: a **DS
Asp-isomerization motif at IMGT 111–112, which falls inside CDR-H3**, where
isomerization can shift binding rather than just adding a degradation species. The
other four are not actionable — IMGT 41, 52 and 118 are germline-invariant
framework tryptophans (the two canonical conserved VH Trp plus the `LEWVS` Trp
before CDR-H2), load-bearing for the fold and flagged in essentially every human VH
of this family, and the N-terminal glutamate at IMGT 1 is ordinary pyroglutamate
heterogeneity that CMC handles. No deamidation (NG/NS) motif and no
N-glycosylation sequon were reported, which are usually the more severe findings.

## What I ran

- `execute_check_liabilities(sequence, chain_name="VH")` → `total_liabilities = 5`,
  `assessment = "Moderate risk"`; Trp oxidation ×3 at IMGT 41, 52, 118 (tool label
  "Aggregation risk"); Asp isomerization ×1, motif `DS` at IMGT 111–112 ("Structure
  changes"); N-terminal glutamate ×1 at IMGT 1 ("CMC-managed, often acceptable").
- `execute_anarci_number(sequence, chain_name="VH")` → `chain_type = H`,
  `species = "human"`, `sequence_quality = "GOOD"`, germline `IGHV3-48*03` /
  `IGHJ3*02` (identity 1.0), `CDR3 = ARDLSAYYYDSSGSPGAFDI`; I took the CDR
  boundaries only, to place `DS` 111–112 inside CDR-H3 and all three Trp in
  framework — the single fact that separates the actionable flag from the rest.

## Limits

- Pure sequence-motif matching: it establishes no solvent exposure, no actual
  isomerization or oxidation rate, and no pH/temperature dependence. A buried DS
  and an exposed DS score identically.
- No structure or paratope prediction was run, so whether the CDR-H3 Asp contacts
  antigen is unknown. Fixing it is therefore **not automatically safe** — it needs
  a paratope check first, and CDR-H3 is the highest-risk region to edit.
- Heavy chain only: no TAP, no paired humanness, no VH–VL interface assessment.
  The "Aggregation risk" label on the Trp findings is the tool's generic
  motif-class annotation, not a computed aggregation prediction for this Fv.
- Germline identity 1.0 to IGHV3-48*03 is an ANARCI assignment, not a humanness
  score; no humanness tool was run.
