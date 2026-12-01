## Answer

Both sequences are valid, complete antibody V domains, and the chain labels you
gave are correct: the first is a heavy V domain, the second a kappa light V
domain. Nothing is malformed — neither is truncated, so there is nothing to
repair and I made no changes. They are not both human: the light chain scores as
fully human (Humatch CNN_L = 1.0, closest family kv1) while the heavy chain does
not (CNN_H = 0.001, closest family hv1), making this a mismatched pair with a
non-human heavy and a human light.

## What I ran

- `execute_anarcii_number` — seq1, `seq_type="unknown"`, `mode="accuracy"`:
  `chain_type="H"`, `sequence_quality="GOOD"`, numbered 113/113 residues over
  IMGT 1–128 with `query_start=0`, `query_end=112` — i.e. the whole input is one
  complete V domain with no unnumbered head or tail.
- `execute_anarcii_number` — seq2, same parameters: `chain_type="K"` (kappa
  light), `sequence_quality="GOOD"`, 107/107 residues over IMGT 1–127,
  `query_start=0`, `query_end=106`. The value I took was the kappa call plus the
  end-to-end numbering.
- `execute_humatch_classify` — heavy + light together, single mode: `cnn_h=0.001`,
  `cnn_l=1.0`, `cnn_p=0.652`, `v_gene_h="hv1"`, `v_gene_l="kv1"`. The two
  per-chain CNN scores are what the humanness answer rests on.

## Limits

- You deselected `anarci_number`, which is the tool that assigns germline and a
  species indication. So I can say the heavy is *not human*, but I cannot name
  which species it is from — no tool I ran reports one. Say the word and I'll run
  it.
- You also deselected `run_humab`, so humanness rests on Humatch alone rather
  than the usual two-tool agreement. The margins here are extreme (0.001 vs 1.0),
  so a second opinion is unlikely to overturn the call, but it is one tool.
- Chain type and completeness likewise rest on ANARCII alone, without the ANARCI
  cross-check.
- Validity is not developability or binding. I ran no liability scan, no TAP, and
  no structure prediction, so this says nothing about whether the pair is
  manufacturable or whether the two chains actually pair well.
- The non-human heavy is fixable by humanisation, but that is an optimization
  task, not a repair of a broken input — it was outside the approved plan, so I
  did not start it.
