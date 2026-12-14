---
name: ab-structure-analysis
description: >-
  Predict an antibody's structure and analyze it — model confidence, the
  paratope (antigen-binding residues), and CDR-loop flexibility. Use when the
  user asks to predict / model an antibody structure, assess model confidence,
  identify the binding site / paratope, or judge whether CDR loops are flexible
  or rigid. Produces a PDB plus a confidence summary, the paratope residues, and
  per-loop flexibility scores, all read from the tool output. Self-contained
  standalone task.
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Antibody structure analysis (predict + interpret)

**Before the first tool call in this skill**, load the paths — a session
started in the user's own folder does not otherwise know where AbI lives,
and this is the only line that works for both a cloned repository and a plugin
install:

```bash
. ~/.config/abi/env.sh      # sets $AbI_HOME and $AbI_PYTHON
```

If that file is missing, AbI has not been set up on this machine: say so
and point at `/abi-setup` rather than guessing a path.


Predict an Fv structure and read three things off it: how confident the model is,
where the paratope (antigen-binding surface) sits, and how flexible the CDR loops
are. Describe-only — it models and reports, it does not redesign the sequence.

All tools are functions in `claude_agent.py`, run from a run dir:
`cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -c "from claude_agent import <fn>; ..."`

## Steps

1. **Predict structure — `execute_predict_structure(heavy, light, output_name=...)`**
   (ABodyBuilder2). Returns `pdb_file` and `mean_bfactor` (mean per-residue RMSPE
   in Å). Interpret from the numbers:
   - **Lower `mean_bfactor` = more confident.** Per-residue values **> 1 Å** mark
     regions the model is likely modelling inaccurately — call those out (they are
     usually the longest / most variable loops).
   - The output PDB is IMGT-numbered with chains **H** and **L** — the downstream
     tools need that. Verify the chain IDs are H/L before step 2/3.

2. **Paratope — `execute_run_paragraph(pdb_file, heavy_chain="H", light_chain="L")`**.
   Returns `binding_residues` — residues predicted to contact antigen
   (probability ≥ **0.734**). Report which residues and which CDRs form the
   paratope. These are the binding-critical positions.

3. **CDR-loop flexibility — `execute_run_itsflexible(pdb_file, predictor=..., ab_chains="HL")`**.
   Returns `flexibility_score` (0–1; **higher = more flexible / multi-conformer**,
   lower = more rigid). Two modes:
   - `predictor="loop"` (default) — scores over the loop residues (default CDR3
     bounds IMGT 107–116).
   - `predictor="anchors"` — scores over the flanking Fv residues (use 105–118).
   Pass `ab_chains="HL"` for a paired Fv. Report the per-loop score(s) as returned.

## Show the structure in the panel, never as an HTML file

**Every 3D view goes to `show_results`, which opens the panel beside the
conversation.** Do not write a viewer page yourself. A hand-rolled page loads
3Dmol from the internet, and on a machine with no outbound connection -- which
is most of them -- it opens as a blank rectangle. The panel bundles its own
copy and works offline.

```
show_results(run_dir=<RUN_DIR>, views=["structure"], focus=<name>)
```

A run that folded one antibody and wrote no results CSV still opens: the panel
reads the PDBs in the directory and shows them, with "not run" wherever a
metric would be. So predict the structure into `$RUN_DIR`, then call
`show_results` on `$RUN_DIR` -- there is nothing else to prepare.

The panel opens full screen for a structure. Say in one line what is on
screen; do not re-describe it at length.

## What to report

- the structure file path,
- overall model confidence (the `mean_bfactor`) and any per-residue > 1 Å regions,
- the paratope residues / CDRs,
- per-loop flexibility score(s), with the `predictor` mode used.

Draw conclusions **from the returned numbers** (e.g. "CDR-H3 flexibility 0.71,
highest of the loops; that region also shows the lowest model confidence"). Do NOT
pre-state what a particular sequence "should" show — read it off the output.

## Params to surface
- `predictor` — `loop` (loop residues) vs `anchors` (flanking residues); name
  which you used and why.
- `ab_chains="HL"` for a paired antibody; residue bounds if you change them from
  the defaults.
- `num_sequences`/`temperature` are not part of this skill — this is analysis, not
  generation.

## Gotchas
- Paragraph and ITsFlexible require an **IMGT-numbered PDB with chains H and L**.
  `predict_structure` provides this; if you feed a PDB from elsewhere, confirm the
  numbering and chain IDs first.
- `predict_structure` uses the GPU (~2.9 GB, ~14 s); Paragraph and ITsFlexible are
  effectively CPU and fast.
- Longer / more variable loops tend to score both lower-confidence and
  higher-flexibility — but report the actual per-loop numbers rather than assuming.
