# operate_07

## Answer

`humatch_humanise` ran cleanly on the pair and returned a humanized variant carrying **27 edits** (16 in VH, 11 in VL) at Humatch humanness scores **CNN_H 0.979, CNN_L 0.996, CNN_P 0.994** — a strongly human-scoring output from a clearly murine parental. I passed the sequences in single mode and deliberately left `target_gene_H` and `target_gene_L` as `None`, because forcing a V-gene family is the framework-*diversity* lever and you asked for a plain run with no framework preference. Humanized VH: `QVQLVQSGAELKKPGASVKVSCKASGFNIKDTYIHWVKQAPGQGLEWMGRIYPTNGYTRYAQKFQGRATITADTSSNTAYMQLSRLTSEDTAVYYCSRWGGDGFYAMDYWGQGTSVTVSS`; humanized VL: `DIVMTQSPKFLSVSLGDRATITCKASQDVNTAVAWYQQKPGHSPKLLIYSASFRYTGVPDRFTGSGSGTDFTLTISSLQAEDVAVYYCQQHYTTPPTFGGGTKVEIK`.

## What I ran

- `execute_humatch_humanise` — single mode, `heavy`/`light` = the supplied pair, `target_gene_H=None`, `target_gene_L=None`, no `csv_file`, no `output_file`. Took from it: `edits=27`, `cnn_h=0.979`, `cnn_l=0.996`, `cnn_p=0.994`, and the two humanized sequences above (raw JSON at `outputs/claude_code/operate_07_2026-09-24_1218/humanise_result.json`).

*What the tool does:* Humatch is a set of per-V-gene CNN humanness classifiers plus a germline-guided mutation loop. It walks framework residues toward the best-matching human V-gene until the chain's CNN score clears a human threshold, then reports the paired score CNN_P. It is a humanness engineering tool, not a developability or affinity tool.

## Limits

- **No parental baseline.** You deselected `humatch_classify`, so I have no tool-derived CNN_H/CNN_L/CNN_P for the input. The 0.979/0.996/0.994 figures are post-humanization only; the size of the improvement is not measured.
- **No numbering run.** You deselected `anarci_number`, so chain types, species and CDR boundaries were never confirmed by a tool. Region assignment of the edits is therefore unverified.
- **Four VH edits sit at a CDR-boundary.** By direct string comparison the changes at sequential positions 61, 62, 66, 67 fall in the `DPKFQD` stretch — framework under IMGT, but inside CDR-H2 under Kabat. Both CDR3 loops and both CDR1 loops are untouched. Confirm with numbering before treating the variant as strictly framework-only.
- **Humanness only.** No TAP, liability, structure or binding assessment was run. High CNN_P says nothing about developability or retained affinity; 27 mutations is a substantial change that warrants binding confirmation.
