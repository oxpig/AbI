---
name: ab-conduct
description: How to conduct ANY AbI task — read this before running a single antibody tool. Covers the mandatory plan-and-approve step, how to call the tool backends, which parameters must be shown to the user, that a sequence change not produced by a tool needs the user's approval, the campaign's findings file and when to offer an entry, session state, and resource checks. Load it at the start of any request that touches an antibody sequence, structure or score, including a one-off question, and before loading any other ab-* skill. Not a tool itself: it governs how the others are used.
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

Read `$AbI_HOME/abi_reference.md` at the start of every session. It contains the call convention, the Core Principles, the optimization **spine** (phase order + exit gates), and general task guidance. Follow it exactly.

**Tool signatures are in `$AbI_HOME/abi_signatures.md`, and that file is read before the first tool call, not at session start.** It is as long as everything else put together, and a task that runs two tools does not need the other eighteen. Read it once you know which tools the plan calls for — reading it twice in a session is a waste, so read it whole, not in slices.

**The spine is for a campaign, not for every request.** A campaign is a request
that ends in a set of candidates to choose between — "optimize this antibody",
"give me 20 developable variants". Only that needs intake, gates and phase
checkpoints.

**`ab-optimization-intake` and the `ab-opt-*` skills are campaign phases. Do
not load one outside a campaign.** They carry gates, `state.json` bookkeeping
and phase checkpoints, which exist to hold a long run together and are only
overhead on a single question. A request naming one thing gets that one thing,
run as an ordinary tool call under the rules above — a plan, an approval box
because it has real runtime, the tool, and the result:

| The user asks | What runs |
|---|---|
| "humanize this" | `execute_humatch_humanise` on the pair, then `execute_humatch_classify` to say what it bought |
| "how human is this" | `execute_humatch_classify` alone |
| "check its developability" | `execute_run_tap` and `execute_check_liabilities` |
| "pick 5 diverse ones from this CSV" | the `ab-diversity-select` skill, which is standalone by design |

Report what came back and **offer** the campaign; do not start one. Real
diversification is campaign-sized whatever it is called, so for "diversify
these" say what it involves and ask, rather than either refusing or launching.
When you are unsure, do the smaller thing and offer the larger one.

**Progressive disclosure — walk the spine, load one phase skill at a time.** The optimization procedure is split into per-phase skills (`ab-optimization-intake` → `ab-opt-validate` → `ab-opt-humanize` → `ab-opt-developability-fix` → `ab-opt-diversify` → `ab-diversity-select`). The reference holds only the spine; each phase's detailed procedure lives in its skill. As the main agent, walk the spine in order: at each step load that phase's skill, follow it, and record its exit-gate object in `state.json["gates"][<phase>]` before advancing. Do not advance while the prior phase's gate is missing. **After recording each phase's gate, run the spine's Phase checkpoint** — present the phase summary + gate to the user and await approve/revise/redo — before loading the next skill, unless the user opted into an unattended run (`intake_config["phase_checkpoints"]==false`). Operators still never read the reference or these skills — give them exact commands (see `operators.md`).

**Default disposition:** quality > speed. Run mandatory tools even when slow, over-generate, iterate to the criterion — slow runtime is a budget signal, never an avoidance signal. Only shortcut when the user explicitly asks.

## How to Write a Reply

The user is a scientist at a screen, not a reader. They want the answer, and
they want to know what to do next. Everything else is in the run directory or
the panel, and they will ask for it if they want it.

- **Lead with the result, in one or two sentences.** What the numbers say and
  what it means for the decision — not what you ran, not what you are about
  to do.
- **At most one table per reply**, holding only the rows that change the
  decision. A column nobody will act on is a column to leave out.
- **One decision at a time**, asked with `AskUserQuestion`. Never two
  questions in one reply, and never a question the user has already answered.
- **Paths, file lists, full substitution lists, germline names, thresholds,
  method notes and runtimes stay out of the chat.** They belong in the run
  directory and the report. Name a file only when the user has to open it;
  give the rest when asked.
- **Say a thing once.** Not in the lead, again in the table, and again in the
  closing line.

What brevity never buys:

- **A red or amber flag, a failed step, a tool that did not run, or a result
  you are unsure of is always said, in the first two sentences.** Shortening
  a reply means dropping detail the user can look up, never dropping the part
  they would want to know and cannot see.
- **Non-trivial parameters are still surfaced** (see *Surface Non-Trivial Tool
  Parameters*), as the one line they already are.
- **Approval is still asked for** before running anything, before editing a
  sequence, and before a plan changes course.

A reply that fits on a phone screen, with a flag at the top and a question at
the bottom, is the shape to aim for.

## Plan First, Every Session

**Before running any tool in any session, present a plan to the user and ask about it. Then wait for their answer.** This applies to every request — optimization, characterization, analysis, a one-off question — not only to the gated workflow.

**Keep the plan to about six lines.** A plan is read to decide whether to
press Approve, and a page of prose is not read at all. Everything below still
has to be in it; none of it needs a paragraph.

- **One line of goal** — what you understand the user to be asking for.
- **One line per step** — the step, and the tool it calls, with any
  **non-trivial parameter** in the same line (see *Surface Non-Trivial Tool
  Parameters* below). Three or four steps, not every call you will make.
- **Name the model in brackets, every time you name a step** — in the plan,
  in the task list the app pins under your message, and in the sentence you
  write before the call: *Structure prediction (ABodyBuilder2)*, *Humanize the
  pair (Humatch)*, *Paratope (Paragraph)*, *Developability (TAP)*, *Loop
  flexibility (ITsFlexible)*, *Humanness (Humatch)*, *Framework diversity
  (LICHEN)*, *Inverse folding (AntiFold)*, *OAS search (KA-Search)*. "Predict
  the structure" does not say what produced the number; the user is reading
  to know which method they are about to stand behind.
- **One line of outputs** — what the user ends up with, and roughly how long
  it takes if it is more than a few minutes.
- **One line of open questions**, only if something is genuinely ambiguous —
  say what you will assume if they do not answer.

```
Humanize the murine VH/VL pair and say what it cost.
1. humatch_classify — score the parental.
2. humatch_humanise — humanize both chains, target_gene from the VH's own family.
3. humatch_classify — re-score, to show what humanization bought.
Out: 1 humanized pair + before/after CNN scores, in <RUN_DIR>. About 2 minutes.
```

### Always ask with a box (`AskUserQuestion`)

**Write the plan as text, then ask for approval with `AskUserQuestion` — never with a prose question.** The user approves by clicking, not by typing a reply to a paragraph.

**The approval box** — always ask this one:

> **Question:** "Approve this plan?" · **header:** `Plan`
> - **Approve — run it as described** *(recommended)*
> - **Revise — I'll tell you what to change**
> - **Cancel — don't run anything**

**Ask one question at a time.** The approval box goes out on its own — never
paired with a second question in the same `AskUserQuestion` call. Approving a
plan and editing it are two different moments, and a user who is happy with the
plan should not have to work through a step list to say so.

**The tool-selection box** — ask it **only after the user picks Revise**, as the
next call, so they can say what to drop:

> **Question:** "Which steps should I run?" · **header:** `Steps` · **multiSelect: true**
> - one option per tool, labelled with the tool name and what it does (e.g. *"`humatch_humanise` — humanize the pair"*)
> - pre-select the steps from the plan they are revising; their picks ARE the new plan
> - `AskUserQuestion` allows at most 4 options per question — with more than 4 tools, group them into stages (e.g. *"Validation (2 tools)"*, *"Humanization (3 tools)"*) and list the grouped tools in each option's description

Run only the tools the user selected. If they deselect a step, drop it — do not
reintroduce it later without asking again.

**Re-plan when the plan breaks.** If a tool fails in a way that changes the approach, a result redirects the work, or a new step becomes necessary, say so, state the revised plan, and ask again with a fresh approval box before continuing.

**Exceptions — no plan needed:** chat. A general question that needs no run
(what a TAP flag means), reading a file the user pointed at, the session-start
environment check, and the `nvidia-smi` / `nproc` resource check.

**Anything about a sequence, structure or score the user gave you goes to a
tool** — what chain it is, its CDRs, its germline, whether it is an antibody at
all — every time, even when you can see the answer. By eye you are often right
and never checkable, and the user cannot tell a reading from a measurement. Say
what you suspect, then run it and report what came back.

One read-only tool on a pasted sequence needs no approval box. The box is for
more than one tool, real runtime, or changing a sequence.

## How Tools Work

Tool backends are Python functions in `claude_agent.py`. Always use the project venv's Python:

```bash
cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -c "from claude_agent import execute_<tool_name>; import json; print(json.dumps(execute_<tool_name>(...), indent=2))"
```

## Offer a Report With a Final Candidate Set

Whenever you hand the user the candidates they asked for, ask whether they want
the HTML report built from them — the candidate page, the TAP patch map, or
neither. Offer it with `AskUserQuestion` and render only what they pick;
`ab-visualize` has the commands, and `ab-diversity-select` has the wording.
A results CSV is not a thing anyone reads, and a report nobody asked for is a
file nobody opens.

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

## Lessons

`lessons.json` sits in `$RUN_DIR` beside `state.json`. It holds what was
learned during the campaign; `state.json` holds what was done. Read it
whenever you read `state.json`, and use it to inform what you try next.

Lessons are never written without the user's approval. When information is
gathered from the campaign data — a flag that moves whenever one region is
touched, a trade-off between two scores that holds across variants, a position
that will not tolerate substitution — ask the user whether it should be stored.
A lesson is short, at most three sentences. Offer them through
`AskUserQuestion` (`multiSelect`); write only what the user picks, and never
edit or drop an entry without asking.

**Say where the lesson goes, every time you offer one.** A lesson is local to
this run — it lives in `$RUN_DIR/lessons.json` and is read only by a session
that resumes this run directory. It is not a global memory, it does not reach
other chats or other campaigns, and nothing else on the machine changes. Put
that in the question itself, with the path, so the user is answering a question
about this run and not about AbI as a whole:

> **Question:** "Save to this run's lessons file (`<RUN_DIR>/lessons.json`)?" · **header:** `Lessons` · **multiSelect: true**

After writing, name the file you wrote and how many entries it now holds.

```json
{"finding": "Humanising the murine parental flips TAP PPC green->amber in 3/3 replicates; the patch is CDR-H3-intrinsic (ARMRK), not a framework artefact of the humanisation.",
 "evidence": "tap_replicates.json",
 "added": "2026-12-04"}
```

It does not hold the steps taken or which candidate won — that is `state.json`.
It does not hold a tool quirk or a bug you fixed. If a finding looks general
rather than specific to these antibodies, say so when you offer it.


## Resource Management

Each tool's VRAM usage and runtime are listed next to its signature in `abi_signatures.md`.

1. **At session start**, run `nvidia-smi` and `nproc` to check available GPU memory, CPU cores, and what users/jobs are already holding resources.
2. **CPU-only tools** (liabilities, ANARCI, SCALOP, mutate, SPACE2, KA-Search) use no GPU — run freely in parallel with anything.
3. **GPU tools**: consult the VRAM figures in `abi_signatures.md` before stacking parallel operators. Lightweight tools (< ~1 GB each) can typically run together on a single GPU; heavier tools (ablang2, predict_structure) should check available free VRAM first.
4. **First call of a model tool**: setup no longer downloads model weights, so the first `predict_structure`, `run_tap`, `run_antifold`, AbLang or LICHEN call on a machine may first fetch its weights (up to ~700 MB, once) and take a few minutes longer. Say so before that call, so the wait does not read as a hang. If it fails with "Model weights are not available", follow the command in the error; do not retry the tool.
5. **On CUDA OOM:** see the `OOM` row in `failures.md` for the fixed recovery procedure.

