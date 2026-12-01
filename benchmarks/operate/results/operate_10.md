# operate_10

## Answer

SCALOP assigned canonical forms to two of the heavy-chain CDR loops: **H1 → `H1-13-A`** (nearest structural template `5odb_A`) and **H2 → `H2-10-B`** (template `4nug_H`). No canonical form was returned for CDR-H3, which is expected — H3 has no canonical classification in the NORTH scheme SCALOP uses. The tool exposes exactly one argument, `sequence`, so the only parameter decision was to pass the VH as a bare single-chain string rather than the `VH/VL` slash-joined form.

## What I ran

- `execute_run_scalop` — `sequence` = the supplied VH as one unjoined chain (no light chain present); scheme `imgt` and definition `north` are fixed internal defaults, not arguments. Took: `canonical_forms = {"H1": "H1-13-A", "H2": "H2-10-B"}`, with per-loop templates `5odb_A` and `4nug_H`.

## Limits

- **Only H1 and H2 were classified.** SCALOP returned no entry for H3, so this run says nothing about the CDR-H3 conformation — the loop carrying most of the binding character here (`DSVPRDNYLYHMDV`, 14 residues). Do not read the two assignments as a whole-paratope structural description.
- **Labels are scheme-bound.** These are NORTH canonical forms on IMGT numbering. `H1-13-A` is comparable only against other NORTH assignments — it is not interchangeable with a Chothia canonical-class label of a similar name.
- **Canonical form is a cluster label, not a coordinate set.** It says the loop falls in a known conformational cluster and names the closest template PDB; it is not a structure prediction and carries no per-residue confidence. If you need actual geometry, predict the structure.
- **No confidence score was returned**, so I cannot tell you how marginal either assignment is, or how close the sequence sits to a cluster boundary. Treat both as unqualified cluster memberships.
- **Single unvalidated chain.** I did not run ANARCI numbering or a liability scan, so nothing here speaks to the chain's integrity, germline, or developability — only to two loop conformations.
