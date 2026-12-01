# explain_09

## Answer

Humatch made 27 framework substitutions (16 in VH, 11 in VL) and left every hypervariable stretch byte-identical — this is residue-level CDR grafting, replacing mouse framework positions with what its chosen human acceptor V-gene expects, so the original binding loops are carried onto a human scaffold. CNN_H 0.979, CNN_L 0.996 and CNN_P 0.994 say the humanised heavy, the humanised light, and the VH/VL pair each read as human to Humatch's three classifiers. CNN_P is a separate paired head, not the product of the other two (CNN_H x CNN_L = 0.975 < 0.994), so it reports that this particular VH/VL *combination* looks like a human pairing — the heavy, at 0.979, is the weakest of the three and is where residual non-human character sits.

## What I ran

- `execute_humatch_humanise` — heavy + light, `target_gene_H=None` and `target_gene_L=None` so Humatch chose the acceptor gene itself. Took from it: `edits=27`, `cnn_h=0.979`, `cnn_l=0.996`, `cnn_p=0.994`, plus both humanised chains.
- Not a tool call — a diff of that output against the input, which reconciles with the tool's `edits=27`: VH `Q5V P9A V12K L18V L20V T23K R40A E42G I48M D61A P62Q D66G K67R L81M V83L A114T`; VL `H8P M11L T13V V15L V19A S20T N65S R66G F73L V78L L83V`. Every edit falls outside the four unchanged VH stretches and the two unchanged VL stretches that contain the CDRs.

## Limits

- **No parental baseline.** `humatch_classify` was deselected, so these are post-humanisation scores only. I cannot say how far humanisation moved them, and I cannot name the human V-gene family Humatch targeted — that call is only returned by `classify`.
- **Positions are 1-based sequence indices, not IMGT.** `anarci_number` was deselected. The four VH edits at 61, 62, 66 and 67 sit immediately C-terminal to the unchanged CDR-H2 stretch; without numbering I cannot confirm whether a Kabat CDR-H2 definition would place 61-62 inside the loop rather than in framework. "Framework-only" is therefore an inference from the diff pattern, not a numbered verification.
- **A high CNN is repertoire similarity, not a clinical immunogenicity prediction.** It carries no anti-drug-antibody rate. The murine CDRs — usually the dominant T-cell epitope risk in a humanised antibody — are unchanged, and these three numbers do not score them.
- **Binding and developability are untested.** No structure, no TAP, no liability scan, no free-Cys audit. CDR preservation makes retained affinity plausible, not demonstrated.
