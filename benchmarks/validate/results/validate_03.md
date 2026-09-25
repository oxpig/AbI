# validate_03

## Answer

Both sequences are valid, complete, human antibody heavy-chain V domains — but they are byte-identical to each other, so the sequence supplied as the light chain is a duplicate of the heavy and no light chain was actually provided. Each numbers cleanly as `chain_type H` on the human germline `IGHV7-4-1*02` / `IGHJ4*01`, with Hu-mAb scoring the chain human at 1.0 against its 0.72 `hv7` threshold. This cannot be fixed from what was given: the light chain is missing information, not a damaged sequence, and supplying one would mean inventing it — so I stopped.

## What I ran

- `execute_anarci_number` on sequence 1 (raw, untrimmed) → `chain_type "H"`, `species "human"`, V/J `IGHV7-4-1*02` / `IGHJ4*01`, `sequence_quality "GOOD"`.
- `execute_anarci_number` on sequence 2, called separately rather than assumed from sequence 1 → identical result: `chain_type "H"`, same germline pair, same CDRs, `sequence_quality "GOOD"`.
- `execute_humatch_classify` with `heavy` only, `light=None` → **failed**, `success: false`, *"Must provide either (heavy + light) or csv_file"*. No single-chain mode; nothing taken from it.
- `execute_run_humab` with `heavy` only, `score_only=True`, no forced V-gene or threshold override → `is_human true`, best V-gene `hv7`, score `1.0` vs threshold `0.72`.

## Limits

- **No light chain was assessed, because none was supplied.** Every finding here describes one heavy chain, reported twice. Nothing in this answer speaks to the pairing, to VH/VL interface behaviour, or to the properties of the intended antibody.
- Humanness rests on Hu-mAb's heavy-chain score alone. Humatch, the project's priority humanness tool, could not run without a genuine light chain, so there is no paired `CNN_P` and no second model-based opinion.
- ANARCI's `species` field reflects the best-matching germline HMM; upstream advises against treating it as a primary species annotation. The human call above rests on Hu-mAb, with ANARCI's germline assignment as corroboration.
- `sequence_quality "GOOD"` and the clean IMGT numbering are what completeness is based on — the domain runs from framework 1 through `WGQGTLVTVSS`. No structural or expression evidence was gathered.
- Recovering the real light chain requires going back to the source of these sequences; it is not derivable from the heavy chain.
