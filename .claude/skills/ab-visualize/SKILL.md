---
name: ab-visualize
description: >-
  Build a self-contained HTML report for an AbI run: the candidate table
  with humanness, TAP, liability and mutation columns, the substitutions marked
  by structural risk, and a 3D viewer showing each candidate superposed on the
  parental. Use when the user asks to see, visualise, plot or review candidates,
  wants a report to send someone, asks "show me the structures" or "which
  mutations are risky", or at the end of a selection run. Also use to look back
  at an older run in outputs/ — it discovers runs by schema, so it works on runs
  made before this skill existed. Also renders TAP's patch map from a TAP output
  directory: use when the user asks why a developability flag is amber or red,
  which residues caused it, or to see a hydrophobic or charge patch on the
  structure. Read-only: it renders what a run produced and changes nothing.
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Visualise a run

Produces one `report.html` that opens anywhere — offline, emailed, or archived
beside the run. 3Dmol.js, the PDB coordinates and the risk calls are all
inlined; there is no server, no CDN and no PyMOL.

**Before the first tool call in this skill**, load the paths:

```bash
. ~/.config/abi/env.sh      # sets $AbI_HOME and $AbI_PYTHON
```

If that file is missing, AbI has not been set up on this machine: say so
and point at `/abi-setup` rather than guessing a path.

## Render

```bash
cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -m abi_report "$RUN_DIR" -o report.html
```

The argument is a run directory **or** a single results CSV. Nothing keys off
filenames: a CSV counts as a variant table when it has a `name` column plus
`VH`/`VL`, and the structure directory is whichever sibling holds the most PDBs
matching those variants. That is why it works on old runs whose layouts differ.

Useful flags, all optional:

| Flag | When |
|---|---|
| `--list` | several tables in one run; shows them with variant and PDB counts |
| `--roles roles.json` | point at a specific roles file from `ab-diversity-select` |
| `--parental ref.pdb` | superpose onto a particular reference structure |
| `--ref NAME` | name the reference variant, when it is not in `config.py` |
| `--max-structures N` | default 40; above that, coordinates are dropped for the least risky and the page says so |

## TAP's patch map

When the question is about a **developability flag** rather than a candidate
set — "why is PNC amber", "show me the hydrophobic patch", "which residues
caused this" — render the patch map instead. The argument is a TAP output
directory, the one holding `Final_Models`:

```bash
cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -m abi_report --patches "$TAP_OUTPUT_DIR" -o patches.html
```

It draws the five flags against TAP's own thresholds and the patch residues on
the structure. **A batch directory gives every antibody in it on one page**,
worst-flagged first: a table of all of them against the same five thresholds,
and a picker that opens any one below it with its own flags, 3D view and
residue ledger. That is the page to render when the question is which of these
candidates is the most developable. `--name` narrows it to a single antibody;
`--max-structures N` (default 25) keeps a large batch from becoming a huge
file — the ones past the cap keep their flags and residues and lose only the
3D view.

Under the structure sits the whole sequence, both chains, each residue
coloured by the same layers as the 3D view — so you can see where a patch
falls in the chain, which the ledger cannot show because it lists only TAP's
scored set. Clicking a residue there or in the ledger names it, says whether
it is CDR or framework, gives its hydrophobicity and charge and which patch
claimed it, and marks it on the structure. Clicking it again puts it back.

Report which residues drive each flagged metric. Grey on that page means **not
scored**, not zero: TAP scores patches in the CDR vicinity only, so a grey
framework residue has no hydrophobicity figure rather than a low one.

## Read the output before reporting it

The command prints what it could and could not do. Pass those on — they change
how much the report is worth:

- **`roles: none found`** → the risk colouring is off. The page still shows
  candidates and structures, but nothing distinguishes a substitution at the
  VH–VL interface from one on the surface. If `ab-diversity-select` ran
  structurally, point `--roles` at its `roles.json` and render again.
- **`no parental row found`** → differences have no baseline. Supply `--ref`.
- **`N/M variants have no PDB`** → those rows appear in the table but cannot be
  inspected in 3D. Say how many.
- **several tables found** → it rendered the one with the most structures. If
  that is not the one the user means, re-run against the CSV directly.

## Open it, don't just name the path

A page the user has to go and find is a page they will not look at. **Send the
rendered file to the user**, every time, for every page this skill produces —
`report.html` and `patches.html` alike, including the automatic render at the
end of a selection. In the Claude Code desktop app that is one call:

```
SendUserFile(files=["patches.html"], display="render", status="normal")
```

`display="render"` is the whole point: it shows the page. Without it, or
through anything that opens a file in an editor or file pane, the user gets
half a megabyte of HTML source and tells you that is not what they asked for.

Three wrong turns, all of which have been taken:

- **Opening it in a file pane or editor.** That renders source, not a page.
- **Sending the user to `xdg-open`, `scp` or a browser.** Compute nodes have no
  display, and none of it is needed — the page goes into the conversation.
- **Rebuilding a viewer inline** because the page "could not be shown". The
  page exists on disk and already has the structure in it. Send that file.

In a client with no way to show a file at all, publish it; give the path only
when there is nothing else.

### What the page may not rely on

Because the page is shown inside the conversation, it renders in a sandboxed
frame with an **opaque origin**, the same condition as opening it from
`file://`. Three things are refused there, all silently:

- **WebWorkers from a blob URL.** This is not hypothetical: 3Dmol computes VDW
  surfaces in exactly such a worker, so the cartoon drew and the surface never
  appeared. `patches.html` now calls `$3Dmol.setSyncSurface(true)`
  unconditionally for that reason — do not put a `location.protocol` guard
  back on it.
- **Anything over the network** — a CDN script, a font, a fetch. Everything is
  inlined, and must stay inlined.
- **Storage and clipboard.**

So a change to the viewer is only verified once it has been looked at **the way
the user will see it**, in the conversation. Opening the file in a browser on a
workstation proves nothing about the frame it will actually render in, and a
fix conditioned on `file://` protects only the case nobody is looking at.

## Anything in 3D goes to the panel

**A structure is shown in the panel, every time, and never as a file the user
has to open.** `show_results` with `views: ["structure"]` opens full screen,
beside the conversation, where it stays while the chat scrolls. That is the
default and it needs no asking: a 3D viewer sent as an 800 kB file is a file
nobody rotates.

A run with no TAP output still draws: the structures are read from the run's
own PDBs. Without TAP there are no flags and no patch colouring, and the panel
says so.

**Then send the page `show_results` wrote.** The result carries `page_file`,
the same page as a file in the run directory. Send it with
`SendUserFile(files=[page_file], display="render")` and the app draws it
beside the conversation. Do this every time you call `show_results`, without
asking: on a session connected over SSH the panel itself never draws -- the
host does not fetch it (`abi_panel/HOST_FINDINGS.md`) -- and this is what
puts the structure on screen. It costs one call and nothing in context.

Where the panel does draw, the rendered page is the same thing twice; say in
one line that it is on the right and move on, rather than describing it.

The risk colouring from `roles.json` (red interface / orange CDR / yellow
solvent-facing / green conservative) is in both. The HTML report is still
what you build when someone needs a file to forward.

## A table in the reply, the panel, or the report

Three ways to show a result. Choose by what the result needs, not by habit:

- **A table in your reply** — a Humatch score, one chain's liabilities, a short
  list of up to about ten rows. It costs nothing, stays in the conversation's
  history and can be copied. Most single-tool results belong here. For
  liabilities give the IMGT region of each motif and say how many fall in a
  CDR, since that is what decides whether one matters.
- **The panel** (`show_results`, when the `abi` server offers it) — for what
  text cannot do: a structure in 3D, the patch map, many candidates side by
  side, sorting, filtering, export, clicking a row to ask about it. Show only
  what the question needs:

  | The user asks | `show_results` arguments |
  |---|---|
  | "Humatch scores of these" | `views: ["compare"]`, `candidates: [...]` |
  | "show me v26_C" | `views: ["structure"]`, `focus: "v26_C"` |
  | "why is v26_C amber?" | `views: ["structure", "developability"]`, `focus: "v26_C"`, `color_by: "patches"` |
  | "is H112 in the paratope?" | `views: ["paratope"]`, `focus: "v26_C:H:112"` |
  | "which mutations are risky?" | `views: ["mutations"]` |
  | "show me the run" | no `views`: the full viewer |

  A structure, or three views or more, opens full screen; a single table stays
  in the chat. The panel's data never enters the conversation (its result is
  under 1 kB), so it is not a reason to hold back. `run_tap` opens its own
  panel with the flags and the patch map.

  When the user clicks a row, the panel tells you: read it with
  `read_widget_context` (tool `mcp__abi__show_results`) before answering a
  question that says "this" or "that one".
- **The report** (`report.html`, `patches.html`) — for anything to keep, send
  or archive, and where the `abi` server is not connected. Open it as above.
  A report is never the way to show a structure when the panel is there; it
  is for the risk colouring and for sending.

## Tell the user what to look at

Then two or three sentences of substance — not a description of the page.
What is worth saying:

- Which candidates carry substitutions at the **VH–VL interface** or inside
  **CDRs**, since those are the ones that risk binding.
- Where humanness was bought with a large mutation count, visible as a high
  CNN score beside a high mutation column.
- Any candidate whose predicted model error is high enough that its structure
  should not be over-read.

Do not narrate the table. The user can sort it themselves.

## Automatic use

`ab-diversity-select` calls this at the end of a selection, so a run produces a
report without being asked. Elsewhere, offer it rather than assuming: a user
who asked a sequence question does not necessarily want a 3 MB file.

## Why the structures are superposed

ABodyBuilder2 folds every sequence independently, so two predicted Fvs come out
in unrelated coordinate frames and overlaying them raw shows nothing but that
fact. Each candidate is rigid-body fitted onto the parental on **framework CA
atoms only** — including the CDRs would let a genuinely different loop drag the
alignment and smear the difference across the whole domain. The reported RMSD is
therefore how well the scaffolds agree, not how similar the loops are.
