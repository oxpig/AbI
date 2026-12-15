# AbI — OPIG Antibody Engineering Assistant

AbI is a [Claude Code](https://claude.com/claude-code) agent that drives OPIG's
antibody engineering tools — for **optimization** (humanization + developability),
**characterization**, **structure analysis**, and **similarity search**. You talk to
it in natural language; it runs the tools, interprets the results, and (for
optimization) walks a gated, user-checkpointed pipeline.

## Start here — with Claude

This is the supported route, and you do not need to know how to code. AbI
runs inside the **Claude Code app**: you type what you want in ordinary
English, and it runs the scientific tools for you.

**1. Open the Claude Code app and pick a folder.** Any folder will do — your
Documents folder is fine. AbI will keep its results there. You are not
expected to put anything in it yourself.

**2. Type these three lines, one at a time**, into the message box, pressing
Enter after each and waiting for it to finish:

```
/plugin marketplace add oxpig/AbI
```

```
/plugin install abi@oxpig
```

```
/abi:setup
```

The third one does the real work: it looks at your computer, installs the right
version of everything, tests it, and tells you what your machine can do. It
takes a few minutes on a good connection and downloads about 1 GB (4 GB on a
computer with an NVIDIA graphics card). You only ever do this once. Each
scientific model downloads the first time you use it.

**3. Then just ask.** For example, paste an antibody sequence and type:

> Can you number this antibody with ANARCI?

or

> How human is this antibody? Humanize it if it needs it.

If something looks wrong later, type `/abi:doctor` and it will tell you what
is broken and how to fix it.

**Turning it off.** Once AbI is installed, Claude reaches for it whenever a
question is about an antibody — which is the point, but not always what you
want. Open the plugins panel and disable `abi`, or set it in
`~/.claude/settings.json`:

```json
{ "enabledPlugins": { "abi@oxpig": false } }
```

Nothing is deleted: the environment and the weights stay where they are, and
enabling it again costs no download. For one answer rather than for good, just
say you want it answered without running anything.

## The environment

`/abi:setup` builds one pinned Python environment (`>=3.11,<3.12`) holding the
tools below. Three entry points share it: the skills, which call the backends in
`claude_agent.py`; `abi_cli.py`, for a shell or a script; and `abi_mcp.py`, which
serves the same tools over MCP — JSON schemas included — to any client that
speaks the protocol.

| Tool | Version | What it does |
|---|---|---|
| ANARCI | `2026.2.13.2` | IMGT / Chothia / Kabat numbering, chain type, species, germline assignment |
| ANARCII | `2.0.5` | alignment-free ML numbering, the successor to ANARCI |
| SCALOP | `fcf193d` | canonical CDR conformation class |
| TAP | `>=2.0.1` | five developability flags — CDR length, PSH, PPC, PNC, SFvCSP — against 934 clinical-stage therapeutics |
| Humatch | `06205ad` | CNN humanness per chain and paired; germline-targeted humanisation |
| Hu-mAb | SAbBox | per-V-gene Random-Forest humanness |
| ImmuneBuilder (ABodyBuilder2) | `1.2` | Fv structure prediction with per-residue predicted error |
| Paragraph | `1052d66` | paratope prediction — the residues that contact the antigen |
| ITsFlexible | `710600a` | per-loop CDR flexibility, in calibrated bands |
| AbLang | `0.3.1` | single-chain language model; restores truncated residues |
| AbLang2 | `0.2.1` | paired VH/VL language model; scores and proposes residues at masked positions |
| LICHEN | `b24c080` | a light chain co-optimized for the given heavy, and its score |
| p-IgGen | `a4030ba` | paired generative model, for expanding a pool past what masking reaches |
| KA-Search | `0.0.20` | nearest neighbours in OAS, by whole-chain or CDR identity |
| SPACE2 | `1c98bd1` | structural clustering of a candidate pool |
| AntiFold | `0.3.1` | inverse folding — redesigns a region against its own structure. DTU, not OPIG |

## Start here — with your own agent, or none

The tools are plain Python and depend on no model, so anything can drive them.

**1. Get the code and build the environment.** You need Python 3.11+ and git.

```bash
git clone https://github.com/oxpig/AbI.git && cd AbI
```

```bash
python3 abi_setup.py
```

Setup detects the machine, builds a GPU or CPU environment accordingly,
verifies the result by running real tools, and prints what this machine can
and cannot do. It downloads about 4.2 GB for the GPU environment (1 GB for
CPU), which unpacks to 8.9 GB (4.3 GB) on disk. You do it once. The model
weights, 1.5 GB in all, are **not** fetched by setup: each tool downloads its
own on first use, into a shared cache. `--fetch-weights` gets them all up
front. The OAS database is **not** fetched by
default: only KA-Search uses it, and the smallest usable tier is another
2.8 GB, so pass `--oas-tier small` if you want to search OAS.
`python3 abi_setup.py --check` reports the state of an existing install
without changing anything.

**2. Then pick a door.**

**MCP**, the usual way to give an agent a set of tools. `abi_mcp.py` serves
all 22 over stdio, and the client gets their names, argument schemas and usage
notes from the server, so there is nothing to declare by hand. It also serves
`abi://reference` as a resource — the tool reference with VRAM and runtime
costs, the Core Principles and the optimization spine — so a client on another
model can read the same operating notes the skills give Claude:

```json
{
  "mcpServers": {
    "abi": {
      "command": "/abs/path/to/AbI/.venv/bin/python",
      "args": ["/abs/path/to/AbI/abi_mcp.py"]
    }
  }
}
```

**The command line**, for scripts, cluster jobs and no agent at all. JSON on
stdout, exit 1 on failure. Run it with the interpreter setup built, from the
repository — the tools are installed in that environment, not on `PATH`:

```bash
.venv/bin/python -m abi_cli list
```

```bash
.venv/bin/python -m abi_cli run_tap --heavy QVQ... --light DIQ...
```

**The agent instructions** are in `.claude/skills/` as plain Markdown: the
gated optimization pipeline and the per-phase procedures. They are written for
Claude Code and name two of its tools — `AskUserQuestion` for the interview
steps, `Artifact` for publishing a report — and the rest is
framework-neutral prose. Adapt them to your own agent as you see fit; we don't
maintain ports. How closely a given model follows a gated procedure is worth
measuring rather than assuming, which is what
`tests/baseline_benchmark_prompts.md` is for.

---

## For developers

`CLAUDE.md` = agent behavior. `abi_reference.md` = Core Principles + the
optimization spine. `abi_signatures.md` = the tool catalog.
`.claude/skills/` = per-phase and standalone procedures.

### Install from a clone

If you would rather have the files yourself, or you want to change them:

```bash
git clone https://github.com/oxpig/AbI.git && cd AbI
```

Then `/abi-setup` inside Claude Code, or without Claude Code at all:

```bash
python3 abi_setup.py
```

Setup detects the machine, builds the GPU or the CPU environment accordingly,
runs a quick check with real tools, and prints what this machine can and cannot
do.

The first run downloads about 4.2 GB for the GPU environment (1 GB for CPU).
Model weights (1.5 GB) download when each tool first runs, and the OAS database
(2.8 GB) only when you ask for it. Useful flags:

| Flag | Why |
|---|---|
| `--check` | report only, change nothing; runs the full check, including TensorFlow and a structure prediction. Also `/abi-doctor` |
| `--fetch-weights` | download every model weight now rather than on first use — do this on a cluster, from a login node |
| `--extra cpu` | force the CPU environment on a machine that has a GPU |
| `--oas-tier none\|tiny\|small\|full` | how much of OAS to fetch (default `none` — only KA-Search needs it) |
| `--env-dir PATH` | build the environment somewhere else — see *Where the environment and the downloads go* |
| `--cache-dir PATH` | keep model weights and the OAS database somewhere else; moves what is already there |

### What setup cannot get for you

One asset is OPIG-internal and has no public source:

| Asset | Blocks | Effect elsewhere |
|---|---|---|
| Hu-mAb Random-Forest models | `run_humab` | none by default — humanness uses Humatch, and Hu-mAb is opt-in |

Inside OPIG, point at the shared copies in `~/.config/abi/config.json` and both
work:

```json
{
  "assets": {
    "humab_models": "/path/to/humab_models"
  }
}
```

Environment variables (`SABBOX_IMAGE`, `HUMAB_MODELS`, `KASEARCH_DB`,
`LICHEN_WEIGHTS`, `OAS_UNPAIRED_PATH`) override anything in that file.

### Where things are kept

Model weights live in `~/.cache/abi`, never inside the environment, so
rebuilding the environment costs no re-download. `python -m abi_weights status`
shows what is cached and `relink` repairs an environment that was rebuilt —
offline and instantly.

A tool that finds its weights missing downloads them on its first call. It
first checks that the host answers within a few seconds, so a machine with no
route out gets a clear error rather than a long timeout. Set
`ABI_NO_AUTO_FETCH=1`, or `"auto_fetch": false` in the config, to turn this off.

> **On a cluster:** run `python3 abi_setup.py --fetch-weights` on a **login
> node**, not inside a job. AntiFold and AbLang download from
> `opig.stats.ox.ac.uk`, which is IPv4-only, and compute nodes often have no
> IPv4 route, so a first-use download from a job will fail. Set `cache_root`
> in the config to shared storage so the job can see what the login node
> downloaded — `$XDG_CACHE_HOME` often points at node-local scratch.

### Where the environment and the downloads go

On the first install, setup asks where to put two things, proposes a place for
each, and shows how much room is free there:

| What | Size | Proposed |
|---|---|---|
| the environment (AbI's software) | about 4 GB on CPU, 7 GB on GPU | `.venv` beside the code for a clone; `${CLAUDE_PLUGIN_DATA}` for the plugin (**not** the plugin root, which a version update replaces) |
| the downloads (model weights, the OAS database) | 1.5 GB, plus the OAS tier you fetch | `~/.cache/abi` |

`/abi:setup` asks with buttons; `python3 abi_setup.py` in a terminal asks at the
prompt, and Enter accepts the proposal. Run without a terminal, setup takes the
proposals. To answer up front, pass `--env-dir PATH` and `--cache-dir PATH`.

Reasons to choose another place: a home directory with a small quota (the free
space shown is the filesystem's, and a cluster quota is usually tighter), a home
on NFS or Lustre where 4 GB of small files is slow to write, or one install
shared by a group. On a cluster, both places must be visible from the compute
nodes.

The answers are recorded in `~/.config/abi/config.json`, so a re-run or a plugin
update reuses them without asking. The plugin and each clone keep their own
environment. To move one later, run setup again with `--env-dir` or
`--cache-dir`:
- **Moving the downloads** moves what is already there.
- **Moving the environment** builds a new one. Setup prints the old one's path
  and size; delete it yourself when you no longer need it.

### Using an environment you already have

`$AbI_PYTHON` names the interpreter the tools run under, and setting it wins
over anything setup recorded:

```jsonc
// .claude/settings.json
{ "env": { "AbI_PYTHON": "/path/to/your/env/bin/python" } }
```

Nothing is installed or checked for you on that path, so `check_availability`
is where to start — it reports per tool what this machine can actually run.
Expect gaps: AbI pins versions that disagree with each other upstream
(`pyproject.toml` records which, and why), and a tool whose dependency resolved
differently will fail on its own.

**Do not point `--env-dir` at an environment you care about.** It is where setup
*builds*, not a way to adopt what is there: `uv sync` prunes whatever the
lockfile does not list.

### OAS database tiers

The tiers differ in **coverage**, not just size. `tiny` holds human heavy chains
only, so `species=` is inert and `chain="Light"` fails outright against it:

- tiny, 10M seqs, 260 MB
- small, 86M seqs, 2.8 GB — the floor for honest results, and what to ask for
- full, 2.4B seqs, 63 GB

Setup fetches none of them. KA-Search is the only tool that reads OAS, so the
download waits until you want it:

```bash
. ~/.config/abi/env.sh && "$AbI_PYTHON" -m abi_config fetch kasearch_db --tier small
```

Inside OPIG the tiers are already on disk — point `$KASEARCH_DB` at one
instead of downloading it.

### Verified on

| Platform | Status |
|---|---|
| Linux + NVIDIA | verified: setup 5/5, every tool 7/7 |
| Linux CPU-only | verified: every tool 7/7 |
| macOS (Apple silicon) | **untested.** No GPU is possible there; some compiled wheels may not have arm64 builds |
| Windows | untested |

## The optimization pipeline

When you ask AbI to optimize or humanize an antibody, it walks a fixed, gated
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

`ab-conduct` carries the operating rules and is read **before any tool runs**:
present a plan and get approval first, show the non-trivial parameters chosen,
keep `state.json` current, and check resources before a long job. Its two
companion files cover delegation (`operators.md`) and tool failures
(`failures.md`). Every other skill opens by loading it.

Each pipeline phase is then a **skill** the agent loads only while that phase is
active (so it isn't holding the whole procedure at once):

| Skill | Phase | What it does |
|---|---|---|
| `ab-optimization-intake` | 0 | Interviews you for campaign requirements → writes `intake_config` (incl. checkpoint preference). |
| `ab-opt-validate` | 1 | ANARCII numbering, chain type; STOP on non-antibody / TCR; restore incomplete chains. |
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
| `ab-visualize` | Build a self-contained HTML report for a run — candidate table, substitutions marked by structural risk, 3D viewer against the parental. Also TAP's patch map: ask why a flag is amber and it renders the five metrics against TAP's thresholds with the patch residues on the structure. Read-only; works on runs made before the skill existed. |

## Example asks

- *"Humanize and optimize this antibody, give me 5 diverse candidates."* → the full
  pipeline above.
- *"Is this an antibody?"* → `ab-characterize`, which also numbers it and
  reports the CDRs, germline, liabilities and humanness.
- *"Predict the structure and tell me the paratope and loop flexibility."* →
  `ab-structure-analysis`.
- *"Find the closest known antibodies to this VH in OAS."* → `ab-search`.

## Tools

CPU tools (fast, free-running): `anarci_number`, `check_liabilities`,
`suggest_liability_fixes`, `mutate_sequence`, `run_scalop`, `run_paragraph`,
`run_itsflexible`, `run_kasearch`, `ablang_restore`.
GPU tools: `humatch_classify`, `humatch_humanise`, `predict_structure`, `run_tap`,
`run_antifold`, `ablang2_score`, `run_lichen`, `run_piggen`.
`run_humab` runs inside the OPIG-internal SAbBox singularity container.
`run_tap` was open-sourced on 2026-12-01 and now runs natively, everywhere.

Full signatures, VRAM/runtime, and usage notes are in `abi_signatures.md`.

### Calling a tool directly

Tool backends are Python functions in `claude_agent.py`. Point `$AbI_HOME` at
your checkout and `$AbI_PYTHON` at the interpreter setup built, then call from a
run directory:

```bash
AbI_HOME=/path/to/AbI
AbI_PYTHON=$AbI_HOME/.venv/bin/python

cd $RUN_DIR && PYTHONPATH=$AbI_HOME "$AbI_PYTHON" -c \
  "from claude_agent import execute_<tool>; import json; print(json.dumps(execute_<tool>(...), indent=2))"
```

`execute_check_availability()` reports which tools can run on this machine and
why not, without running any of them.

### The CLI and the MCP server

`abi_cli.py` and `abi_mcp.py` both read their tool list, parameters and JSON
schemas from the `execute_*` functions themselves, via `abi_tools.py` -- so a
tool that gains a parameter gains it in both with neither file touched. Useful
flags:

| Flag | Why |
|---|---|
| `--args FILE` | arguments as a JSON object, for batch calls; `-` reads stdin |
| `--run-dir DIR` | run there, so models and TAP directories land together |
| `--compact` | one line of JSON instead of indented |

For an MCP client, give the **file** path (`.../abi_mcp.py`), not
`-m abi_mcp`: the client starts the server from its own working directory,
where the module would not be on the path. That directory is also where the
tools write their output.

## Layout

```
claude_agent.py          tool backends (the execute_* functions)
humatch_wrapper.py       Humatch shell-out helper (required by humatch tools)
abi_reference.md         Core Principles + the optimization spine
abi_signatures.md        tool catalog: signatures, VRAM/runtime, usage notes
CLAUDE.md                points at ab-conduct; a plugin root's CLAUDE.md is
                         never loaded as context, so the rules ship as a skill
.claude/skills/          ab-conduct (operating rules) + per-phase + standalone
.claude/commands/        /abi:setup, /abi:doctor, /abi:report

abi_setup.py            install, verify and report on this machine
abi_config.py           where assets live; abi_weights.py caches them
abi_tools.py            the tools read out of claude_agent.py, once
abi_cli.py              python -m abi_cli <tool> --flags
abi_mcp.py              MCP over stdio
abi_tap_annotation.py   TAP's per-residue patch annotation
abi_report/             HTML reports: a run, or TAP's patch map

tests/                   skill-check + benchmark prompts, regression + timing
outputs/                 run directories (state.json, results, structures, logs)
```

## The research branch

All benchmarking and research materials are available on the
[`research`](https://github.com/oxpig/AbI/tree/research) branch.

```bash
git clone --branch research https://github.com/oxpig/AbI.git AbI-research
```

## Third-party code

The 3D viewer in every report is [3Dmol.js](https://3dmol.csb.pitt.edu/)
v2.1.0, unmodified, under BSD-3-Clause. Its build bundles `pako`,
`iobuffer`, `netcdfjs` and `upng-js`, all MIT. All five notices are in
`abi_report/static/3Dmol-min.js.LICENSE.txt`, and every rendered report
carries them inline with the library itself.

## Licence

AbI is released under the BSD 3-Clause Licence — see [`LICENCE`](LICENCE).
Copyright © 2026, University of Oxford.

The tools AbI drives carry their own licences, and installing AbI installs
them. Check the licence of any tool whose output you intend to publish or use
commercially: several are academic-use only, and AbI's licence does not extend
to them.

## Citation

*To be added.*

## Not for clinical use

AbI is a research tool. It reports what the models predict, not what a molecule
will do in an animal or a person. Nothing it produces has been experimentally
validated by AbI itself, and no output of it is a substitute for laboratory
characterisation.
