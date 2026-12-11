---
description: Build a visual report for a set of antibody candidates
argument-hint: "[run directory, or a CSV of candidates]"
---

Build an HTML report for antibody candidates and show the user what is in it.
Do NOT read `abi_reference.md`, `abi_signatures.md` or the optimization phase skills — this is a
reporting task and works on any candidate table, whether or not AbI
produced it.

Load the `ab-visualize` skill and follow it. In short:

```bash
. ~/.config/abi/env.sh
PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -m abi_report $ARGUMENTS -o report.html
```

**If `$ARGUMENTS` is empty**, do not guess. Ask what to render, offering:

- a run directory under `outputs/` — add `--list` first to show what is there,
  with variant and structure counts, and let them pick
- a CSV of their own candidates, from anywhere. It needs a `name` column plus
  `VH` and/or `VL`; every other column is optional and the report simply shows
  what it finds. The sequences do not have to have come from AbI

**A single sequence is the wrong input.** There is nothing to compare and the
file would be several MB for one row — answer in chat instead, or point at
`ab-characterize`.

Then read what the command printed and pass on what it could not do, in plain
language — missing structures, no parental row, risk colouring disabled for
want of a `roles.json`. A report that silently lacks its risk colouring looks
complete and is not.

Give the path, then two or three sentences on what is worth looking at:
substitutions at the VH–VL interface or in CDRs, humanness bought with a large
mutation count, any candidate whose predicted model error is too high to read
much into its structure. Do not narrate the table.
