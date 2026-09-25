# operate_17

## Answer

Paragraph ran successfully on `ab1.pdb` and predicted a paratope of **22 binding residues out of the 67 residues it scored**, at its fixed probability threshold of **0.734** — 10 on the heavy chain and 12 on the light chain. The highest-confidence contacts are L38 TYR (p=0.984), H37 TYR (0.979), H55 TYR (0.975), H38 PRO (0.971) and H106 PHE (0.972); the full set spans all six CDRs plus a few flanking positions. I passed `heavy_chain="H"` and `light_chain="L"` because those are the chain IDs actually present in the file, which I confirmed by parsing the PDB's chain column before calling the tool.

## What I ran

- `execute_run_paragraph` — `pdb_file=assets/ab1.pdb`, `heavy_chain="H"`, `light_chain="L"`; took the 22-residue `binding_residues` list (and `binding_residues_count=22`, `total_residues=67`, `threshold=0.734`) as the result.
- Shell `awk` over the PDB chain column (not an `execute_*` tool) — confirmed the only chain IDs present are `H` and `L`, which is what justified the two chain arguments.

## Limits

- **Paragraph scores only the CDR vicinity, not the whole Fv.** `total_residues=67` is the CDR-proximal window it evaluates, so "22 of 67" is a fraction of the scored window, not of the variable domain. A framework residue that genuinely contacts antigen would never appear.
- **The 0.734 cutoff is fixed inside the wrapper and is not a parameter.** Residues just below it are not non-binders — L117 PHE (0.415), L67 ARG (0.190) and H-chain near-misses sit in a grey zone. Treat the list as a ranked prediction, not a binary partition.
- **This is an antigen-agnostic prediction from structure alone.** No antigen was supplied, and Paragraph does not use one; it predicts propensity to be paratope, not contacts with any particular epitope. It is not a substitute for a complex structure or an experimental epitope map.
- **The input is a predicted/modelled structure**, so paratope accuracy inherits its coordinate error. I did not run a confidence check on `ab1.pdb`, so I cannot state its per-residue reliability.
- If these residues will gate downstream design, note the workflow rule that paratope positions are not to be mutated — that applies to all 22, and prudently to the grey-zone residues too.
