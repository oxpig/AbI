# operate_01

## Answer

ANARCI numbered the sequence successfully as a complete antibody **heavy chain** (`chain_type="H"`, `is_antibody=true`, `is_tcr=false`), with all 121 residues numbered across IMGT positions 1–128 and `sequence_quality="GOOD"`. Its closest germlines are **IGHV3-30\*01** at 84.7% identity and **IGHJ2\*01** at 85.7%, with CDR1 `GFTFSNYT`, CDR2 `ISHDGRNR`, and CDR3 `ARDGPDRPMGDLDY`. The V-gene identity of 84.7% is well below what a directly germline-derived human V region would show, so this reads as a diverged or engineered IGHV3-30 rather than a close germline match.

## What I ran

- `execute_anarci_number` — passed the 121-residue sequence and `chain_name="operate_01_H"` (a label only; the tool exposes no scheme, species, or threshold argument). Took from it: `chain_type="H"`, `species="human"`, `sequence_quality="GOOD"`, 121/121 positions numbered over IMGT 1–128, `evalue=1.8e-55`, `bitscore=177.7`, germlines IGHV3-30\*01 (0.847) / IGHJ2\*01 (0.857), and the three CDRs above.

**What the tool does:** ANARCI aligns a query against germline HMMs to assign a standard numbering scheme (IMGT here) to an antibody variable domain, which is what makes positions comparable across different antibodies. As wrapped in this project it also returns the chain type, the best-matching germline V and J genes with identities, the CDR sequences, and a completeness/quality verdict.

**Why these parameters:** there were no scientific knobs to choose — `sequence` and `chain_name` are the only arguments, and `chain_name` does not affect numbering. The one real decision was not to pre-empt the chain call: I labelled the input `_H` from inspection but let `chain_type` come from the tool. I used `anarci_number` rather than `anarcii_number` as requested, which also suits this query because species and germline assignment were wanted and ANARCII returns neither.

## Limits

- `species="human"` is the species of the best-matching germline HMM, not a species determination — upstream explicitly advises against ANARCI as a primary species annotation tool. Combined with 84.7% V identity, it means *closest human HMM*, not *human germline-derived*.
- CDRs are ANARCI's IMGT-scheme boundaries. Kabat or Chothia definitions cut the same loops differently, so these strings are not interchangeable with CDRs from another scheme.
- `last_imgt_position=128` alongside 121 residues reflects normal IMGT numbering gaps, not truncation.
- This is a heavy chain alone. No light chain was supplied, so nothing here speaks to the pair.
- Numbering only: no liability scan, humanness score, developability assessment, or structure was run, so this result says nothing about those properties.
