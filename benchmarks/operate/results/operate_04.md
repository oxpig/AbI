# operate_04

## Answer

`execute_suggest_liability_fixes` flagged **10 liabilities** on this VH and proposed candidate point mutations for 9 of them. Six sit in CDRs (an `NSS` N-linked glycosylation site and an overlapping `NS` deamidation motif at IMGT 111, `DS` isomerization at 107–108, `DP` fragmentation at 116–117, `NS` deamidation at CDR2 59/62, and Trp oxidation at W114) and are all labelled *moderate — CDR mutation may affect binding*; four are framework (Trp oxidation at W41, W52, W118, plus the N-terminal glutamate) and carry `low` risk, except the N-terminal E1, for which the tool offers no substitution and returns `mutation: null` / "requires expert review". Nothing was mutated — this call is advisory only.

## What I ran

- `execute_suggest_liability_fixes` — `sequence=<the VH, verbatim>`, `chain_name="VH"` (the tool's only two parameters; no temperature, seed, region or threshold exists). Took from it: `total_liabilities = 10` and the full `suggestions[]` list of motifs, IMGT positions, regions and per-fix risk labels.

I did not run `check_liabilities`; you scoped the run to the single tool, and `suggest_liability_fixes` returns its own `total_liabilities` count, so no number here is unsourced.

## Limits

- **Motif matching, not structure.** The tool is deterministic pattern matching over the sequence. It does not know solvent exposure, so a buried `NS` and an exposed one are reported identically; it does not predict whether any site is actually modified in cell culture.
- **The reported IMGT positions look unreliable for the CDR3 motifs.** The `NSS` glycosylation site is returned as `imgt_positions: [111, 111, 111]` and the `NS` deamidation as `[111, 111]` — three and two residues sharing one number. Resolve exact positions with `anarci_number` before applying any CDR3 mutation.
- **Risk labels are heuristic, not measured.** "moderate — CDR mutation may affect binding" is assigned by region, not by any binding or structural calculation.
- **Heavy chain only.** No light chain was supplied or inferred, so no pairing, interface or whole-Fv developability judgement is included.
- **No cysteine finding was returned.** The CDR3 contains cysteines; whether that reflects the tool's motif set or a genuine non-issue was not established by this call.
- **Fixes are unvalidated.** The tool's own `usage` note says to apply one mutation at a time with `mutate_sequence` and re-validate. None of that was done here.
