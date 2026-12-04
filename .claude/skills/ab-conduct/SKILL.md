---
name: ab-conduct
description: How to conduct ANY AbI task — read this before running a single antibody tool. Covers the mandatory plan-and-approve step, how to call the tool backends, which parameters must be shown to the user, that a sequence change not produced by a tool needs the user's approval, the campaign's lessons file and when to offer a new entry, session state, and resource checks. Load it at the start of any request that touches an antibody sequence, structure or score, including a one-off question, and before loading any other ab-* skill. Not a tool itself: it governs how the others are used.
---

# Conducting an AbI task

These are AbI's operating rules. They are not optional, and they apply to
every request that runs a tool -- a full optimization campaign and a one-line
"number this sequence" alike.

Two longer references sit beside this file. Read them when you reach the
situation they cover, not before:

- `operators.md` -- when and how to delegate tool execution to subagents.
- `failures.md`  -- what to do when a tool fails, by error class.

## Paths & Portability

This project has no fixed install location. Three names stand in for every path in
this file:

| Name | Meaning | Default |
|---|---|---|
| `$AbI_HOME` | the directory holding `claude_agent.py` -- a checkout, or the installed plugin | `git rev-parse --show-toplevel`, else the current directory |
| `$AbI_PYTHON` | the project interpreter | `.venv/bin/python` beside the code, or wherever `abi_setup.py` built it |
| `$RUN_DIR` | this session's output directory | `$AbI_HOME/outputs/claude_code/<case_name>_<timestamp>` |

Resolve the first two by sourcing what `abi_setup.py` wrote — it is the only
thing that reliably knows where the code and the interpreter are, and the same
line works whether AbI was cloned or installed as a plugin:

```bash
. ~/.config/abi/env.sh      # sets $AbI_HOME and $AbI_PYTHON
```

If that file does not exist, AbI has not been set up here. Say so and point
at `/abi-setup`; do not guess a path. For a checkout you are developing in,
set the two variables yourself and they win.

**Shell state does not persist between Bash calls — only the working directory
does.** So each command block below re-establishes what it needs. To use a
different interpreter, set `AbI_PYTHON`; to run from outside the repository, set
`AbI_HOME`. Both can be set in `.claude/settings.json` under `env`.

## Instructions

read `$AbI_HOME/abi_reference.md` at the start of every session. It contains tool signatures, the Core Principles, the optimization **spine** (phase order + exit gates), and general task guidance. Follow it exactly.

**Progressive disclosure — walk the spine, load one phase skill at a time.** The optimization procedure is split into per-phase skills (`ab-optimization-intake` → `ab-opt-validate` → `ab-opt-humanize` → `ab-opt-developability-fix` → `ab-opt-diversify` → `ab-diversity-select`). The reference holds only the spine; each phase's detailed procedure lives in its skill. As the main agent, walk the spine in order: at each step load that phase's skill, follow it, and record its exit-gate object in `state.json["gates"][<phase>]` before advancing. Do not advance while the prior phase's gate is missing. **After recording each phase's gate, run the spine's Phase checkpoint** — present the phase summary + gate to the user and await approve/revise/redo — before loading the next skill, unless the user opted into an unattended run (`intake_config["phase_checkpoints"]==false`). Operators still never read the reference or these skills — give them exact commands (see `operators.md`).

**Default disposition:** quality > speed. Run mandatory tools even when slow, over-generate, iterate to the criterion — slow runtime is a budget signal, never an avoidance signal. Only shortcut when the user explicitly asks.

## Plan First, Every Session

**Before running any tool in any session, present a plan to the user and ask about it. Then wait for their answer.** This applies to every request — optimization, characterization, analysis, a one-off question — not only to the gated workflow.

The plan must state:
1. **Goal** — what you understand the user to be asking for, in one or two sentences.
2. **Steps** — the ordered steps, and which tool each step calls.
3. **Non-trivial parameters** — the scientific/strategic choices you intend to make on the user's behalf (see *Surface Non-Trivial Tool Parameters* below).
4. **Outputs** — what files/results the user gets at the end.
5. **Open questions** — anything ambiguous in the request, and what you'd assume if they don't say.

### Always ask with a box (`AskUserQuestion`)

**Write the plan as text, then ask for approval with `AskUserQuestion` — never with a prose question.** The user approves by clicking, not by typing a reply to a paragraph.

**The approval box** — always ask this one:

> **Question:** "Approve this plan?" · **header:** `Plan`
> - **Approve — run it as described** *(recommended)*
> - **Revise — I'll tell you what to change**
> - **Cancel — don't run anything**

**The tool-selection box** — add this second question **whenever the plan involves more than 2 tools**, so the user approves the tool list itself rather than swallowing it whole:

> **Question:** "Which steps should I run?" · **header:** `Steps` · **multiSelect: true**
> - one option per tool, labelled with the tool name and what it does (e.g. *"`humatch_humanise` — humanize the pair"*)
> - pre-select nothing; the user's picks ARE the plan
> - `AskUserQuestion` allows at most 4 options per question — with more than 4 tools, group them into stages (e.g. *"Validation (2 tools)"*, *"Humanization (3 tools)"*) and list the grouped tools in each option's description

Run only the tools the user selected. If they deselect a step, drop it — do not reintroduce it later without asking again.

**Re-plan when the plan breaks.** If a tool fails in a way that changes the approach, a result redirects the work, or a new step becomes necessary, say so, state the revised plan, and ask again with a fresh approval box before continuing.

**Exceptions — no plan needed:** answering a question from what you already know, reading a file the user pointed at, the session-start environment check, and the `nvidia-smi` / `nproc` resource check. Everything that generates or modifies sequences, or costs real runtime, needs an approved plan.

## How Tools Work

Tool backends are Python functions in `claude_agent.py`. Always use the project venv's Python:

```bash
cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -c "from claude_agent import execute_<tool_name>; import json; print(json.dumps(execute_<tool_name>(...), indent=2))"
```

## Ask Before You Edit a Sequence

Any change to a sequence that did not come out of a tool needs the user's approval first — one you would type yourself, or a mutation a tool made that you would revert. Show the change, say why, and ask. Being right is not permission.

## First Thing Every Session

Before running any tools, create an output directory and work from there:

```bash
AbI_HOME="${AbI_HOME:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
RUN_DIR="$AbI_HOME/outputs/claude_code/<case_name>_$(date +%Y-%m-%d_%H%M)"
mkdir -p "$RUN_DIR" && cd "$RUN_DIR"
```

Tell the user the output directory path.

Then verify the Python environment is healthy. If this fails, stop and tell the user — do not proceed with any tool calls:

```bash
AbI_HOME="${AbI_HOME:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
"${AbI_PYTHON:-$AbI_HOME/.venv/bin/python}" -c "import anarci, torch" && echo "ENV OK" || echo "ENV BROKEN"
```

## Surface Non-Trivial Tool Parameters to the User

Before (or at the moment of) invoking any tool, write a short one-line note to the user naming the **non-trivial parameters** being used and the chosen value. The user must be able to see which scientific/strategic choices are being made on their behalf.

**Report these** (they change the scientific output):
- `temperature` (AntiFold, p-IgGen)
- `seed` (AntiFold) — omit for a fresh seed per call; report the seed the call returns, since it is what makes the run reproducible
- `mask_positions_heavy` / `mask_positions_light` — which 1-based sequence positions are masked
- `regions` (AntiFold) — which regions are being redesigned
- `num_sequences` / `n` — how many outputs will be generated
- `germline_seed`, `target_gene` (LICHEN, Humatch) — framework constraint
- `cdrs` (LICHEN) — whether original CDRs are being preserved
- `developable` (p-IgGen) — whether developability filter is on
- `filtering` list (LICHEN)
- `allowed_regions` / `ranking` / `cross_pair` from `diversity_config` — every time a diversity tool runs
- `top_k` / variant-expansion choice for ablang2
- TAP thresholds and filtering cutoffs when non-default

**Format:** one line before the call, e.g.
> *Running AntiFold on hv3_kv1.pdb with `temperature=0.2`, `regions="CDR1 CDR2 CDR3"`, `num_sequences=10`.*
> *Masking FWH3 positions `[70,85,95]` on hv1_kv1 for ablang2 restore (ranking=balanced → top_k=2).*

When delegating to an operator, include the same one-line note in your user-facing message before the Agent call — the operator's JSON return is silent, so this is the only moment the user sees what was chosen.

**Say it once, and don't explain where it came from.** A runtime or VRAM figure is worth one clause when it changes what the user should expect — *"this will take several minutes on CPU"* — and is worth nothing on the calls after that. Do not derive it: which threshold the input fell under, what the usual figure is, why this case differs from the last one, what `abi_reference.md` says about it. State the consequence; the reasoning goes in only if the user asks why. This applies to every expectation you set, not just time: one clause, no provenance.

## State Tracking

Maintain a `state.json` file in `$RUN_DIR` to survive context compression and session crashes.

### Write state after every major step:

```json
{
  "task": "short description of what user asked",
  "current_step": "what you are doing now",
  "completed_steps": ["step1", "step2"],
  "pending_steps": ["step3", "step4"],
  "key_files": {
    "results": "results_case_22.csv",
    "structures": "structures_batch/",
    "log": "optimization_log.txt"
  },
  "decisions": [
    "Why you chose approach X over Y"
  ],
  "errors": [
    "Tool X failed with error Y — retried / skipped / asked user"
  ]
}
```

### Rules:
1. **At session start:** check if `state.json` exists in `$RUN_DIR`. If yes, read it and resume from the current step. Do NOT repeat completed steps. Read `lessons.json` beside it in the same breath (see *Lessons* below).
2. **After each major step:** update `state.json`. Move the completed step from `pending` to `completed`.
3. **Before any major decision:** re-read `state.json` to refresh your memory — context may have been compressed.
4. **On error:** log the error in `state.json` before retrying or moving on.
5. **key_files:** track every important file you create so you (or a resumed session) can find them.

## Lessons — Read Them, Then Offer to Add One

`lessons.json` sits in `$RUN_DIR`, beside `state.json`, and holds what this
campaign found the hard way. `state.json` records what was done; this records
what it taught you. It stays with the run it came from: it is not in the
repository, it is never shipped with AbI, and no other user's lessons appear
in it.

**Read it whenever you read `state.json`** — at session start and on resume —
and say nothing about it unless something in it bears on the work:

```bash
cat "$RUN_DIR/lessons.json" 2>/dev/null || echo "no lessons yet"
```

A new campaign starts empty, so the lessons that matter are the ones a long
campaign accumulates about its own antibodies and tools. When the user starts
a run that continues earlier work, read that run's file too — they will tell
you which directory.

A lesson that applies changes what you do — a slower runtime to expect, a
parameter to avoid, a return shape to parse differently. Follow it, and say
in one clause that you are (*"masking FW3 only — a lesson here says whole-FW
masks collapse CNN_P"*). A file that is written and never read is the reason
the previous version of this was deleted.

**At the end of a run, offer what you learned.** Only when the run actually
turned something up: a tool behaved in a way its signature does not predict,
a parameter mattered more than expected, a result contradicted what the
reference implies. Nothing surprising happened on most runs, and then you
offer nothing.

Propose **at most three**, each **one sentence**, then ask with
`AskUserQuestion` — one option per lesson, `multiSelect: true`, plus "none of
these". Write only what the user picks. Never write a lesson without asking,
and never edit or drop one already in the file without asking.

```json
{
  "tool": "humatch_classify",
  "lesson": "single-mode returns lowercase keys (cnn_h, cnn_l, cnn_p); res.get('CNN_H') silently returns None.",
  "added": "2026-12-04",
  "confidence": "medium"
}
```

`confidence` is `high` when you saw it more than once, `medium` once, `low`
when you are inferring. A lesson worth keeping is one that would change the
next run.

**What does not belong here:** what was *done* — the steps taken, the files
written, which candidate won. That is `state.json`, and duplicating it here
makes both harder to read. Nor a bug you fixed in the code, nor anything
already written in `abi_reference.md`. A lesson about this campaign's own
antibodies is exactly right; a restatement of its history is not.

If a lesson turns out to hold beyond this campaign, say so when you offer
it — it belongs in `abi_reference.md`, where every future run will read it.

## Resource Management

Each tool's VRAM usage and runtime are listed next to its signature in `abi_reference.md`.

1. **At session start**, run `nvidia-smi` and `nproc` to check available GPU memory, CPU cores, and what users/jobs are already holding resources.
2. **CPU-only tools** (liabilities, ANARCI, SCALOP, mutate, SPACE2, KA-Search) use no GPU — run freely in parallel with anything.
3. **GPU tools**: consult the VRAM figures in `abi_reference.md` before stacking parallel operators. Lightweight tools (< ~1 GB each) can typically run together on a single GPU; heavier tools (ablang2, predict_structure) should check available free VRAM first.
4. **On CUDA OOM:** see the `OOM` row in `failures.md` for the fixed recovery procedure.

