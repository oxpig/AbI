# ABagent — OPIG Antibody Engineering Assistant

ABagent is a [Claude Code](https://claude.com/claude-code) agent that drives OPIG's
antibody engineering tools — for **optimization** (humanization + developability),
**characterization**, **structure analysis**, and **similarity search**. You talk to
it in natural language; it runs the tools, interprets the results, and (for
optimization) walks a gated, user-checkpointed pipeline.

> **Scope:** this is a research project wired to the OPIG cluster. Tool paths,
> the venv, and the shared datasets are absolute paths under `/scratch/.../ABagent`
> and `/opig-shared/...`. It runs as-is on that cluster; elsewhere the tools and
> datasets won't be present.

`CLAUDE.md` = agent behavior. `abagent_reference.md` = tools + Core Principles + the
optimization spine. `.claude/skills/` = per-phase and standalone procedures.

## Environment setup

```bash
bash setup_env.sh            # creates conda env "abagent"
conda activate abagent
```

Or manually: `conda env create -f environment.yml`, `conda activate abagent`, then
`bash install_extras.sh` (installs antifold, biopandas, and ITsFlexible with
`--no-deps` — required because their pins conflict with the rest of the stack).

> **Note:** `run_tap` and `run_humab` need the OPIG-internal SAbBox Singularity image
> (`/opig-shared/datasets/SAbBox/singularity/sabbox.sif`); without it these two tools
> won't run. Every other tool works from the conda env alone.

## The optimization pipeline

When you ask ABagent to optimize or humanize an antibody, it walks a fixed, gated
pipeline — **one phase at a time, pausing for your approval between phases**:

- **Phase 0 — Intake** — asks what you want: objective, how many candidates, how
  diverse, V-gene breadth, mutation budget, and whether to checkpoint each phase or
  run unattended.
- **Phase 1 — Validate** — numbers both chains (ANARCI), confirms they're antibody
  variable domains (**stops** on a TCR or non-antibody), notes chain type + species,
  and restores any truncated chain.
- **Phase 2 — Check humanness → humanize if needed** — scores humanness with **two**
  tools (Humatch + Hu-mAb). If a chain isn't human enough, it humanizes the
  *framework* (keeping the CDRs / binding loops intact) and builds variants across
  therapeutic V-gene families.
- **Phases 3–4 — Assess & fix developability** — runs **TAP** (aggregation / charge /
  hydrophobicity flags) and scans for **sequence liabilities**, then fixes issues
  in priority order: targeted liability fixes → framework charge/hydrophobicity
  compensation → CDR fixes only as a last resort. One change at a time, re-scored
  after each.
- **Phase 5a — Diversify** — over-generates a pool of candidates (LICHEN, AbLang2
  masking, …), then screens them for anything that risks antigen binding.
- **Phase 5b — Select** — picks the final N by the axis you choose: structural
  diversity, distinct mutations, mutation-count spread, or best score.

Two rules hold throughout: **binding comes first** (CDRs/paratope are protected,
generated residues are re-checked), and **no single fix is stamped onto every
candidate** without a real search for alternatives.

## Skills

Each pipeline phase is a **skill** the agent loads only while that phase is active
(so it isn't holding the whole procedure at once):

| Skill | Phase | What it does |
|---|---|---|
| `ab-optimization-intake` | 0 | Interviews you for campaign requirements → writes `intake_config` (incl. checkpoint preference). |
| `ab-opt-validate` | 1 | ANARCI numbering, chain type / species; STOP on non-antibody / TCR; restore incomplete chains. |
| `ab-opt-humanize` | 2 | Humanness via Humatch + Hu-mAb (Hu-mAb refines the Humatch output); framework V-gene diversity. |
| `ab-opt-developability-fix` | 3–4 | TAP + liabilities, then directed liability / framework / CDR fixes. Holds the TAP + liability tables. |
| `ab-opt-diversify` | 5a | 3-question diversity gate, over-generation (LICHEN + AbLang2), binding-risk screens, reflection checkpoint. |
| `ab-diversity-select` | 5b | Structure-aware final selection + selection-intent question (structural / distinct-mutations / mutation-count-spread / score-first). Bundled Python scripts. |

**Standalone tool skills** (not part of the pipeline — use any on their own):

| Skill | What it does |
|---|---|
| `ab-search` | KA-Search over OAS — closest / most similar antibodies, similar-CDR3 relatives, repertoire proximity. Defaults to the `small` DB, not the misleading `tiny` default. |
| `ab-characterize` | One-pass profile of a sequence: number + chain type + species + CDRs + closest germline, liabilities scan, humanness snapshot. Describe-only. |
| `ab-structure-analysis` | Predict structure (ABodyBuilder2) + model confidence + paratope (Paragraph) + CDR-loop flexibility (ITsFlexible). |

## Example asks

- *"Humanize and optimize this antibody, give me 5 diverse candidates."* → the full
  pipeline above.
- *"What is this antibody?"* → `ab-characterize`.
- *"Predict the structure and tell me the paratope and loop flexibility."* →
  `ab-structure-analysis`.
- *"Find the closest known antibodies to this VH in OAS."* → `ab-search`.

## Tools

CPU tools (fast, free-running): `anarci_number`, `check_liabilities`,
`suggest_liability_fixes`, `mutate_sequence`, `run_scalop`, `run_paragraph`,
`run_itsflexible`, `run_kasearch`, `ablang_restore`.
GPU tools: `humatch_classify`, `humatch_humanise`, `predict_structure`, `run_tap`,
`run_antifold`, `ablang2_score`, `run_lichen`, `run_piggen`.
`run_tap` and `run_humab` run inside the SAbBox singularity container.

Full signatures, VRAM/runtime, and usage notes are in `abagent_reference.md`.

### Calling a tool directly

Tool backends are Python functions in `claude_agent.py`. Point `$ABAGENT_ROOT` at
your checkout, then call from a run directory:

```bash
export ABAGENT_ROOT=/path/to/ABagent

cd $RUN_DIR && PYTHONPATH=$ABAGENT_ROOT \
  $ABAGENT_ROOT/venv/bin/python -c \
  "from claude_agent import execute_<tool>; import json; print(json.dumps(execute_<tool>(...), indent=2))"
```

## Agentic tool wrappers (experimental)

Every ML tool (not `execute_python`/`execute_think`/`execute_memory_*`) has a second,
opt-in entry point: `execute_<tool>_agentic(...)` next to the plain `execute_<tool>(...)`.
The plain function is unchanged — instant, deterministic, no new dependency. The
`_agentic` version instead runs a narrowly-scoped [Claude Agent SDK](https://pypi.org/project/claude-agent-sdk/)
agent (`abagent/core/agentic.py`) whose only tool is that one wrapped function: the
agent calls it, and if the call fails, reasons about the error and retries with
adjusted parameters — using known per-tool gotchas (container `/tmp` limits, timeout
scaling, bad-input vs. real-failure distinctions, …) baked into its system prompt in
each `agents/<tool>/agentic.py`. This is the SDK's own multi-turn tool-use loop, not a
hand-written retry loop.

```python
from claude_agent import execute_run_tap, execute_run_tap_agentic

execute_run_tap(heavy=..., light=...)                 # instant, deterministic
execute_run_tap_agentic(heavy=..., light=...)          # LLM round-trip, autonomous troubleshooting
```

Trade-off: each `_agentic` call is a real LLM invocation (cost + ~seconds of latency,
more with retries), and needs the `claude-agent-sdk` pip package plus a `claude` CLI on
PATH with working credentials — importing `claude_agent` never requires either; only
actually calling an `_agentic` function does, and it fails with a clear `ImportError` if
they're missing. Use the plain function unless you specifically want autonomous
troubleshooting. This is groundwork for future multi-agent optimization flows, not yet
wired into the gated pipeline or the skills.

## Testing

- `tests/skill_check_prompts.md` — manual prompts to confirm each **skill** triggers
  and runs correctly (with a verified example Fv).
- `tests/baseline_benchmark_prompts.md` — the task benchmark set (characterization,
  flexibility, OAS search, optimization).

## Layout

```
abagent_reference.md     tool catalog + Core Principles + the spine (always loaded)
CLAUDE.md                agent behavior: orchestrator / operators / checkpoints
claude_agent.py          back-compat shim: re-exports every execute_* from abagent/
abagent/                 tool implementations, one directory per wrapped tool
  core/                    shared IMGT numbering, liability tables, config paths,
                             agentic.py (SDK-agent troubleshooting machinery)
  agents/<tool>/tool.py    execute_<tool>() + any helper scripts it owns
  agents/<tool>/agentic.py execute_<tool>_agentic() -- opt-in SDK-agent wrapper
  sandbox/                 execute_python (restricted data-transformation exec)
  memory/                  flat-file antibody memory store
.claude/skills/          per-phase + standalone skills
tests/                   skill-check + benchmark prompts
outputs/                 run directories (state.json, results, structures, logs)
```

### Code organization

Tool backends live under `abagent/`, one directory per wrapped tool (ANARCI,
Humatch, Hu-mAb, TAP, AntiFold, LICHEN, p-IgGen, …) instead of one flat
3000-line file. Each `agents/<tool>/tool.py` exposes `execute_<tool_name>()`
and owns any helper scripts it needs (e.g. `agents/humatch/wrapper.py`).
Constants and logic shared across tools — IMGT CDR/vernier positions, the
ANARCI-numbering parser, the liability/safe-fix tables, cluster paths — live
in `abagent/core/`. `claude_agent.py` at the repo root is a thin re-export
shim kept for compatibility with the invocation pattern below; new code
should import directly from `abagent.agents.<tool>.tool`.
