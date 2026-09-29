# explain_11

## Answer

p-IgGen scores this pair at a mean per-token log-likelihood of **−0.630**, equivalently a perplexity of **1.878**. The log-likelihood is the model's average log-probability of each residue given all residues before it, so it measures how *antibody-like* the pair looks to a model trained on paired natural repertoires — it is a naturalness score, not affinity, stability or developability. A perplexity of 1.878 means that, averaged over every position, the model was effectively choosing among roughly 1.9 amino acids rather than the 20 available, i.e. it found the sequence highly predictable — which is what near-germline human V-domains should look like.

## What I ran

- `execute_run_piggen(heavy, light, developable=False)` — both chains supplied, so the tool ran in scoring mode on the base model (not the developability finetune); no temperature/top_p, which are generation-only. Took `log_likelihood = -0.6302378` and `perplexity = 1.8780572`.
- `execute_anarci_number(heavy)` — took `chain_type=H`, `species=human`, `v_gene=IGHV4-61*02`, CDR-H3 = `ARERYFYGDYGPDYYYYYMDV` (IMGT, 21 residues).
- `execute_anarci_number(light)` — took `chain_type=K`, `species=human`, `v_gene=IGKV3-11*01`.

## Limits

- **No baseline was scored.** Only this one pair was run, so −0.630 has nothing to sit against. The value is length-normalised and therefore genuinely comparable across sequences — but that property only pays off once a cohort is scored. Do not read "good" or "bad" into the number in isolation; there is no threshold in this output.
- **No per-residue decomposition.** p-IgGen returned a single sequence-level number for the concatenated heavy+light string. The score cannot be attributed to any region, and cannot even be split between the two chains, from this output. The germline-matched frameworks are the plausible general driver, but that is an inference from ANARCI's germline assignment, not something p-IgGen reported.
- **Naturalness is not quality.** A high likelihood says the pair resembles the training repertoire. It does not predict binding, expression, aggregation or immunogenicity. Use TAP and liability scanning for developability, Humatch/Hu-mAb for humanness.
- **Base model only.** `developable=False`. The developability-finetuned model answers a different question and would return a different number.
