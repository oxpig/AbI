# explain_16 — CDR canonical form assignment

## Answer

All five canonically-classifiable loops were assigned a form: **H1-13-A, H2-10-B, L1-13-A, L2-8-A, L3-10,11-A**, each matched to a PDB template, meaning every loop outside CDR-H3 falls into a known, well-populated North structural cluster rather than an unusual or unclassifiable conformation. The binding site's scaffold is therefore structurally conventional and template-modelable, consistent with the near-germline V-genes ANARCI called (IGHV3-23*01 at 0.888 identity; IGLV1-44*01 at 0.935). SCALOP returned no entry for CDR-H3, so the loop that normally carries most of the specificity is exactly the one this assignment cannot describe.

## What I ran

- `execute_run_scalop` — VH and VL joined by `/` in one call, SCALOP defaults (`scheme='imgt'`, `definition='north'`); took `canonical_forms` = `{H1: H1-13-A, H2: H2-10-B, L1: L1-13-A, L2: L2-8-A, L3: L3-10,11-A}`, with templates 5odb_A, 4nug_H, 4fqj_L, 4x0k_L, 4fqh_L and no H3 key.
- `execute_anarci_number` (heavy) — took `chain_type` H, `v_gene` IGHV3-23*01 at 0.888 identity, CDR3 `AYHSSEWPKDYYGMDV`.
- `execute_anarci_number` (light) — took `chain_type_name` "Lambda light", `v_gene` IGLV1-44*01 at 0.935 identity.

## Limits

- The labels are **North definitions on IMGT numbering**. They are comparable only with other North/SCALOP assignments — not with Chothia canonical classes, whose cluster names look similar but mean something different.
- **CDR-H3 has no canonical form** in this scheme and none was returned. The 16-residue H3 here is unclassified; characterizing it requires structure prediction, which was not run.
- Assignment is sequence-based cluster matching. The template PDB is the cluster exemplar, **not a model of this antibody** — no structure was predicted, and no assignment confidence score was returned to weigh how marginal any call was.
- Canonical form describes **backbone conformation only**. It supports no claim about affinity, specificity, expression, developability or humanness.
- For engineering use: identical canonical forms before and after a mutation are necessary but not sufficient evidence that the loop conformation survived — side-chain and H3 effects sit outside what this call sees.
