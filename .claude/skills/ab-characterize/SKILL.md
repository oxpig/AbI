---
name: ab-characterize
description: >-
  Characterize an antibody sequence in one pass — number it, identify chain type
  and species, list the CDRs and closest germline, scan for sequence liabilities,
  and take a humanness snapshot. Use when the user asks "is this an antibody?" or
  "what is this antibody?", pastes a sequence and asks anything about it, wants
  to annotate / number a sequence, identify its chain / species / germline, list
  its CDRs, check it for liability motifs, or get a quick humanness read, without
  optimizing or mutating it. Describe-only: it reports, it does not change the
  sequence. Self-contained standalone task.
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Antibody characterization (one-pass annotate)

**Before the first tool call in this skill**, load the paths — a session
started in the user's own folder does not otherwise know where AbI lives,
and this is the only line that works for both a cloned repository and a plugin
install:

```bash
. ~/.config/abi/env.sh      # sets $AbI_HOME and $AbI_PYTHON
```

If that file is missing, AbI has not been set up on this machine: say so
and point at `/abi-setup` rather than guessing a path.


A quick, describe-only profile of an antibody chain (VH and/or VL): what it is,
its CDRs and germline, any liability motifs, and how human it looks. No mutation,
no optimization — just a clear picture of the input.

All tools are functions in `claude_agent.py`, run from a run dir:
`cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -c "from claude_agent import <fn>; ..."`

## Steps

1. **Number & identify — `execute_anarcii_number(sequence)`** per chain, the
   default numbering tool. Returns `is_antibody`, `chain_type` (H / K / L / A /
   B), `cdrs`, `sequence_quality`, `score`, `note`. It numbers what v1 rejects —
   nanobodies, VNARs, TCRs, truncated and engineered scaffolds — so "is this an
   antibody?" gets an answer rather than a failure to align. It takes ~14 s per
   chain, not instant.
   - **STOP** if `is_antibody=false` — not a variable domain.
   - **STOP** if `chain_type` is A or B — that's a TCR, not an antibody.
   - If `sequence_quality="INCOMPLETE"`, say so — the chain is truncated/missing
     residues; optionally restore with `execute_ablang_restore` (mark gaps with
     `*`) and re-number before reporting, rather than profiling a partial chain.
   - If `note` says `chain_type "H"` may be single-domain and the input could be
     camelid or shark, re-run with `seq_type="vhh"` before calling it a VH.

   **Then `execute_anarci_number(sequence)` per chain for `species` and
   `germlines`** — ANARCII returns neither, and the profile is built around
   both. It is under a second per chain. Where the two disagree on chain type or
   whether this is an antibody at all, ANARCII decides; say that v1 disagreed.
   Report v1's `species` as an indication, not a finding — upstream does not
   recommend ANARCI as a primary species annotation tool, and on a single-domain
   chain it will name a confident human or mouse germline that is simply wrong.

2. **Liabilities — `execute_check_liabilities(sequence)`** per chain. Returns
   `total_liabilities` and a per-motif list with `count`, `motifs_found`
   (with IMGT positions), and `risk`. Report the count and each motif; note that
   this is a motif scan — flagging is not the same as a required fix.

3. **Humanness snapshot — `execute_humatch_classify(heavy=..., light=...)`**.
   Returns CNN_H, CNN_L, CNN_P (0–1; higher = more human-like). Read: <0.5 low,
   0.5–0.8 moderate, >0.8 good, >0.9 excellent.
   - CNN_P (the paired score) needs **both** chains. With only one chain, report
     just that chain's CNN (CNN_H or CNN_L) and say CNN_P is unavailable.

4. **Optional — canonical forms `execute_run_scalop(sequence)`** → the CDR loops'
   canonical structural forms, if the user wants structural context.

## What to report

A compact per-chain profile:
- chain type (from `anarcii_number`) + species + closest germline (from
  `anarci_number`),
- each CDR sequence and its length,
- liability count and the specific motifs (with positions and risk),
- humanness snapshot (CNN_H/L, and CNN_P if paired),
- (optional) canonical forms.

State conclusions from the actual tool output — do not assert what the sequence
"should" be. Interpret for the user (e.g. "3 liabilities, all low-risk framework
Met") rather than dumping raw JSON.

## Params / notes
- These tools have few knobs; `chain_name` is just a label. Say which tools ran.
- `check_liabilities`, `anarci_number`, `run_scalop` are CPU and instant;
  `anarcii_number` is CPU but ~14 s per chain; `humatch_classify` uses the GPU
  (~8 s). All are cheap enough to run inline.
- Number VH and VL as separate `anarcii_number` / `anarci_number` /
  `check_liabilities` calls; pass both together to `humatch_classify` for CNN_P.
