## Answer

The pair was humanised with Humatch's CDR-preserving humaniser, which rewrites framework
only. It made 13 framework substitutions — 7 in the heavy chain (M18L, A41P, A44G, P45L,
L48V, Q78K, V115T) and 6 in the light (L21I, N22T, L40P, I58V, F87Y, L106I), positions
1-based on the input sequences — reaching Humatch CNN_H 0.956, CNN_L 0.996, CNN_P 1.0.
All six CDRs are byte-identical to the input, confirmed by re-numbering the output.

Humanised heavy:
EVKLLESGGGLVQPGGSLRLSCAGSGFTFTDFYMNWIRQPPGKGLEWVGFIRDKAKGYTTEYNPSVKGRFTISRDNTKNMLYLQMNTLRAEDTATYYCAREGHTAAPFDYWGQGTMVTVSS

Humanised light:
DIKMTQSPSFLSASVGDRVTITCKASQNIDKYLNWYQQKPGESPKLLIYNTNNLQTGVPSRFSGSGSGTDFTLTISSLQPEDVATYYCLQHISRPRTFGTGTKLEIK

## What I ran

- `execute_anarci_number` on each input chain (no non-default parameters) — heavy typed H,
  light typed K, both `sequence_quality: GOOD`; took the CDR strings as the baseline
  (H: GFTFTDFY / IRDKAKGYTT / AREGHTAAPFDY; L: QNIDKY / NTN / LQHISRPRT).
- `execute_humatch_humanise` with `heavy`, `light`, `target_gene_H=None`, `target_gene_L=None`
  (Humatch picks the nearest human V-gene family) — took the two humanised sequences plus
  `edits=13`, `cnn_h=0.956`, `cnn_l=0.996`, `cnn_p=1.0`.
- `execute_anarci_number` on each humanised chain — took the output CDR strings; they match
  the baseline exactly, and chain lengths are unchanged (121 / 107).

## Limits

- No parental humanness baseline: `humatch_classify` on the input was in my plan but the user
  deselected it, so the before-score is unmeasured. The improvement is not quantified — only
  the end state is.
- Humatch is the sole humanness signal. Hu-mAb, the standard second opinion, was declined, so
  no independent classifier has confirmed these scores.
- Developability was not assessed: `check_liabilities` was deselected and TAP was never in
  scope. The 13 new framework residues have not been screened for liability motifs, charge or
  hydrophobic patches.
- ANARCI still calls the humanised heavy's closest V-germline **mouse IGHV7-1-1\*01 at 83.2%**,
  unchanged from the input. CNN_H 0.956 is Humatch's classifier score, not a germline-identity
  jump. The light chain did move, 76.1% → 81.5% identity to human IGKV1-33\*01.
- Framework-only humanisation leaves binding untested. Several edited positions are Vernier-
  adjacent and could reshape CDR presentation; affinity needs experimental confirmation.
