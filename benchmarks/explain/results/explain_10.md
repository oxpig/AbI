# explain_10 — AbLang2 score on the VH/VL pair

## Answer

AbLang2 scored the pair at `pseudo_log_likelihood = -0.5632` with `confidence = -0.2658` over 234 residues (both values are mean-per-token, so they compare across variants of different length). A low p(observed) means the model assigned little probability mass to the residue you actually have at that position, given the rest of both chains — it is a statement about how unusual the residue looks in the context of paired antibody repertoires, not a measure of stability, affinity, or immunogenicity. The standout here is **heavy position 60 (V), p(observed) = 0.0051** while the model puts 0.545 on Y — a confident disagreement at the first framework residue after CDR-H2, where the IGHV4-39 germline carries Y.

## What I ran

- `execute_ablang2_score(heavy=..., light=...)` — no masks, so SCORE mode, `chains="HL"` (each chain conditioned on its partner). Took `pseudo_log_likelihood = -0.5632`, `confidence = -0.2658`, and the per-residue `probability` / `top_predicted` / `top_probability` table.
- `execute_anarci_number(sequence=..., chain_name="H"/"L")` — used only to map sequence positions to regions and germlines: `IGHV4-39*01` (0.929) and `IGKV1-12*01` (0.924), CDR-H3 `ARIGHCSGGNCHGTNAFDI`, CDR-L1 `QGIDRW`, CDR-L3 `QQAADFPLA`.

The low-p(observed) positions split into two kinds. **Confident disagreements** — the model concentrates on a different residue: heavy V60 (0.0051 vs Y at 0.545), light D30 in CDR-L1 (0.069 vs S at 0.523), heavy H119 in FR4 (0.274 vs Q at 0.576), light S49 in FR2 (0.426 vs Y at 0.501), heavy S124 (0.351 vs T at 0.535). **Flat distributions** — the model is simply uncertain, and no residue scores well: heavy I100 (0.121, best alternative P at only 0.253) and heavy T111 (0.130, best R at 0.216), both inside CDR-H3.

## Limits

- A low p(observed) is not a defect call. CDR-H3 positions score low because the model has no strong expectation anywhere in that loop — the near-flat `top_probability` there is the tell, and those residues are likely the binding determinants.
- These are model likelihoods, not calibrated probabilities, and I have no baseline distribution from comparable antibodies in this run, so `-0.5632` cannot be labelled good or bad on its own — it is only useful against variants of this same pair.
- The scan says nothing about developability or immunogenicity; the unpaired CDR-H3 cysteines and any liability motifs would need `run_tap` / `check_liabilities`, which I did not run.
