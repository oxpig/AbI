# operate_15

## Answer
p-IgGen ran successfully in `light_to_heavy` mode and returned 10 of 10 requested pairs, each consisting of the supplied light chain preserved verbatim plus a de-novo heavy partner; all 10 heavy chains are distinct and range from 117 to 130 aa. p-IgGen is a small (22M-parameter) autoregressive protein language model trained on paired antibody sequences: given one chain as a prompt it generates a plausible partner chain (CDRs included), and given both chains it instead scores the pair. Parameters were the published generation protocol — `temperature=1.2`, `top_p=0.95` — with the base rather than the developability-finetuned model.

## What I ran
- `execute_anarci_number(sequence=<input>, chain_name="input_light")` — confirmed the input is a lambda light chain (human `IGLV3-1*01`/`IGLJ2*01`, 107 numbered positions, quality GOOD), which is what determines that p-IgGen should be given it as `light=`.
- `execute_run_piggen(light=<input>, n=10, temperature=1.2, top_p=0.95, developable=False)` — returned `mode="light_to_heavy"`, `n_generated=10`, empty `notes`; outputs in `outputs/claude_code/operate_15_2026-09-24_1230/piggen_output_20260924_123225_d680f6/generated_sequences.txt`.

Parameter reasoning: the sequence was passed as `light=` because supplying exactly one chain is what puts p-IgGen in partner-generation mode, and ANARCI confirmed which slot it belongs in. `temperature=1.2` and `top_p=0.95` are the sampling settings from p-IgGen's own generation protocol, so they reproduce the behaviour the model was characterised with rather than an arbitrary sharpening or flattening of the distribution. `developable=False` keeps the base model, since the request was for the tool's standard behaviour, not the TAP-filtered finetune (which would also want `temperature≈1.25` to hold diversity). `n=10` is the wrapper default and enough to show the mode works. `bottom_n_percent` was left `None`: it is a de-novo-only likelihood filter that upstream ignores below `n=100`, so passing it here would have been a no-op.

## Limits
- The heavy chains are generated de novo, CDR3 included. They are not derived from any known binder of this light chain and carry no binding evidence — nothing here predicts affinity or specificity for any antigen.
- No developability, humanness or structural check was run on the 10 outputs; `developable=False` means not even p-IgGen's own TAP-trained filter was applied.
- Sampling is stochastic and the wrapper exposes no seed, so a rerun gives a different set of 10.
- ANARCI's `species: human` is a best-matching-germline indication, not a species assignment.
