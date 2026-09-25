## Answer

ANARCII numbered the sequence successfully as an antibody **heavy chain** (`chain_type="H"`), assigning all 121 residues to IMGT positions 1–128 with a confidence score of 30.36 and `sequence_quality="GOOD"`. The IMGT CDRs are CDR1 `GFTFSDAW`, CDR2 `IKSNSGGGTT`, and CDR3 `TAPRLAGATRDC`. It is not a TCR chain (`is_tcr=false`), and the full query (residues 0–120) aligned with no truncation.

## What I ran

- `execute_anarcii_number` — `sequence` = the supplied chain, `chain_name="operate_02"`, `seq_type="unknown"` (auto-detect across models), `mode="accuracy"`, `cpu=True`. Took from it: `chain_type="H"`, `score=30.36`, IMGT span 1–128 over 121 numbered positions, the three CDRs above, and `sequence_quality="GOOD"`.

**Why those parameters.** `seq_type="unknown"` is the default and the safe choice: a specific `seq_type` *forces* that model, which can return a confidently-scored but spurious chain type. This input gave me two reasons not to pre-commit — an atypical FR2 (`WVRLSPGKGLEWVG`, where the canonical motif is `WVRQAPGKGLEWVS`) and a cysteine at the end of CDR3, both features seen in camelid single-domain VHH. Auto-detect let the tool decide rather than me. `mode="accuracy"` over `"speed"` because this is one sequence and runtime is irrelevant, so there is nothing to buy by trading accuracy away. `cpu=True` because the tool uses no GPU, leaving the GPU free. `chain_name` is a cosmetic label for traceability.

**What the tool does.** ANARCII (Greenshields-Watson et al. 2026) is the alignment-free machine-learning successor to ANARCI: it assigns a numbering scheme (IMGT here) to an immunoglobulin-fold sequence, returning chain type, per-position numbering, and scheme-defined CDRs. Because it is alignment-free it numbers inputs ANARCI rejects — nanobodies, shark VNARs, TCRs, and truncated or engineered scaffolds — and handles CDR insertions more reliably.

## Limits

- **No species, no germline.** ANARCII assigns neither, by design. If you need either, that requires `anarci_number` — and its species output is an indication, not a finding.
- **`chain_type="H"` does not distinguish a conventional VH from a single-domain VHH/VNAR.** The tool flagged this itself in its `note`. Given the atypical FR2 and the CDR3 cysteine, this sequence is a genuine candidate for a nanobody; resolving it needs a confirmation run with `seq_type="vhh"`, which I did not do.
- **The CDR3 cysteine is unpaired relative to the canonical intradomain pair.** I am reporting it as an observation from the returned CDR3, not as a liability result — no liability tool was run.
