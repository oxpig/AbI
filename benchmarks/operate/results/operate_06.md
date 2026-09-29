## Answer

Humatch scored this pair as fully human: CNN_H = 1.0, CNN_L = 1.0, paired CNN_P = 1.0 — the maximum on all three. Its top V-gene calls are **hv1** for the heavy chain and **lv3** (lambda) for the light. By this metric the pair needs no humanisation.

## What I ran

- `execute_humatch_classify` — single paired mode: `heavy` and `light` passed directly, `csv_file=None`, batch-only args (`heavy_col`, `light_col`, `name_col`) left at defaults. Took from it: `cnn_h=1.0`, `cnn_l=1.0`, `cnn_p=1.0`, `v_gene_h="hv1"`, `v_gene_l="lv3"`.

**Why those parameters.** This classifier exposes no scientific knobs — no temperature, seed, threshold or region selection. The only real decision is single versus batch mode, and single is right here for a reason beyond convenience: in batch mode the wrapper *derives* CNN_H/CNN_L by taking the best-scoring V-gene column, because the batch CSV carries per-V-gene scores but not the chain-level CNN outputs. Single mode reads Humatch's own CNN_H and CNN_L directly, so for one pair it is the more faithful reading — leaving the batch column arguments unused at their defaults. I passed both chains rather than one so that CNN_P, the paired score that matters for a therapeutic candidate, would be computed at all.

**What the tool does.** Humatch is a set of CNN classifiers scoring how human an antibody looks — one over the heavy chain, one over the light, one over the pair — each on a 0–1 scale where 1 is indistinguishable from human germline-derived repertoire. It also reports the V-gene family each chain most resembles, the value you feed to `humatch_humanise`'s `target_gene_H` / `target_gene_L` to steer framework humanisation toward a chosen germline.

## Limits

- **The scores are saturated.** All three returned exactly 1.0, the ceiling. That says the classifier sees nothing non-human, but it leaves no headroom: you cannot rank this pair against another 1.0 pair, or detect a small humanness regression after downstream edits, using this number.
- **Humanness only.** Humatch says nothing about developability, stability, or binding — a sequence can score 1.0 and still carry liability motifs or TAP flags. By eye, not via any tool, the heavy chain's CDR3-proximal region appears to hold cysteines beyond the canonical intradomain pair; confirming that needs `check_liabilities` and `run_tap`, neither of which I ran.
- **No independent numbering.** The V-gene calls are Humatch's own; I did not run `anarci_number`, so chain type, germline, and CDR boundaries are unconfirmed by a second tool.
