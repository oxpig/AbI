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

### Required data and model weights

Model weights and OAS data are **not** in this repo — they are large and have their
own upstream homes. Each is a one-time download.

| Asset | Needed by | Get it from | Point the code at it |
|---|---|---|---|
| LICHEN weights (98 MB) | `run_lichen` | Zenodo [`doi:10.5281/zenodo.15917096`](https://doi.org/10.5281/zenodo.15917096) | save as `models/lichen_model_weights.pt`, or set `LICHEN_WEIGHTS=/path/to/model_weights.pt` |
| Pre-aligned OAS database | `run_kasearch` | one of the tiers below | `KASEARCH_DB=/path/to/oasdb_dir` |
| OAS study metadata CSVs | `run_kasearch` | <http://opig.stats.ox.ac.uk/webapps/ngsdb/unpaired/> | `OAS_UNPAIRED_PATH=/path/to/unpaired/`, or pass `local_oas_path=None` to query the live OAS service |

KA-Search database tiers differ in **coverage**, not just size — tiny holds human
heavy chains only, so `species=` is inert and `chain="Light"` fails against it:

- tiny, 10M seqs, 260 MB — <https://zenodo.org/record/7562025/files/OAS-aligned-tiny.tar>
- small, 86M seqs, 2.8 GB — <https://zenodo.org/record/7562025/files/OAS-aligned-small.tar>
- full, 2.4B seqs, 63 GB — <http://opig.stats.ox.ac.uk/webapps/ngsdb/kasearch_aligned_oas/OAS-aligned-paper-version-20230111.tar>

Both env vars fall back to the shared OPIG mirrors when unset, so OPIG users need
set nothing. If an asset is missing the tool reports which variable to set rather
than failing deep inside the library.

**Downloaded automatically on first use — nothing to do:** ABodyBuilder2 weights
(from Zenodo) and AntiFold weights (541 MB, from `opig.stats.ox.ac.uk`, into
`<site-packages>/models/model.pt`).

**Bundled inside the pip packages — nothing to do:** AbLang, AbLang2, Humatch,
Paragraph and ITsFlexible all ship their own weights.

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

## Testing

- `tests/skill_check_prompts.md` — manual prompts to confirm each **skill** triggers
  and runs correctly (with a verified example Fv).
- `tests/baseline_benchmark_prompts.md` — the task benchmark set (characterization,
  flexibility, OAS search, optimization).

## Layout

```
abagent_reference.md     tool catalog + Core Principles + the spine (always loaded)
CLAUDE.md                agent behavior: orchestrator / operators / critic / checkpoints
claude_agent.py          tool backends (execute_* functions)
humatch_wrapper.py       Humatch shell-out helper (required by humatch tools)
.claude/skills/          per-phase + standalone skills
tests/                   skill-check + benchmark prompts
outputs/                 run directories (state.json, results, structures, logs)
```
