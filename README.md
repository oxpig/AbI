# AbI — OPIG Antibody Engineering Assistant

AbI is an AI assistant for antibody engineering, providing a natural-language
interface to OPIG's antibody engineering tools. It runs tools, interprets
results, and supports both individual analyses and multi-step antibody
optimisation workflows.

No programming experience is required.

<!-- VIDEO: upload AbI_demo.mp4 in GitHub's README editor (drag it into the
     text box) and replace the line below with the URL GitHub inserts,
     https://github.com/user-attachments/assets/..., on a line of its own. -->
https://github.com/user-attachments/assets/REPLACE-WITH-UPLOADED-VIDEO-ID

## Quick start

AbI runs inside the [Claude Code](https://claude.com/claude-code) app.

1. Open the Claude Code app and choose a folder (any folder — AbI saves its
   results there).
2. Type these three commands into the message box, one at a time:

   ```
   /plugin marketplace add oxpig/AbI
   ```

   ```
   /plugin install abi@oxpig
   ```

   ```
   /abi:setup
   ```

3. Paste an antibody sequence and ask a question, for example:

   > Can you assess the humanness score of this antibody?

Setup automatically installs dependencies, tests them, and reports what your
machine can run. It is a one-time step of a few minutes (about 1 GB to
download, 4 GB with an NVIDIA GPU). If something goes wrong later, type
`/abi:doctor`.

The `abi` plugin can be disabled or re-enabled at any time from the plugins panel.

> [!WARNING]
> **Private or proprietary sequences.** The scientific tools run on your own
> machine, but everything you type or paste into the conversation, including
> sequences, and the tool results AbI reads back are sent to Anthropic's AI
> model to be processed. Do not paste confidential sequences unless your
> organisation's data policy allows it.

## What can AbI do?

| Capability | Example prompt |
|---|---|
| Characterise a sequence — numbering, chain type, species, CDRs, germline, liabilities, humanness | *"Is this an antibody? What can you tell me about it?"* |
| Assess and improve humanness | *"Can you assess the humanness score of this antibody?"* |
| Check developability | *"Run TAP on this antibody."* |
| Predict and analyse structure — model confidence, paratope, CDR-loop flexibility | *"Predict the structure and tell me the paratope and loop flexibility."* |
| Search known antibodies in OAS | *"Find the closest known antibodies to this VH."* |
| Run a full optimisation campaign | *"Humanise and optimise this antibody and give me 5 diverse candidates."* |
| Visualise results | *"Show me the candidates and which mutations are risky."* |

<table align="center">
  <tr>
    <td align="center" valign="top" width="50%">
      <img src="docs/screenshots/structural-risk.png" alt="A humanised antibody candidate with each substitution coloured by structural risk" width="400"><br>
      <em>Visualisation of mutation risks identified by AbI, coloured by where each substitution sits in the structure.</em>
    </td>
    <td align="center" valign="top" width="50%">
      <img src="docs/screenshots/structure-viewer.png" alt="AbI report showing a predicted structure coloured by Paragraph paratope score" width="400"><br>
      <em>The predicted paratope, coloured by Paragraph score.</em>
    </td>
  </tr>
</table>

## Optimisation workflow

For a full optimisation, AbI works through these phases in order, pausing for
your approval between them (or running unattended, if you ask it to):

1. **Intake** — agrees the objective, number of candidates and mutation budget.
2. **Validate** — numbers both chains and confirms they are antibody variable domains.
3. **Humanise** — scores humanness and humanises the framework, leaving the CDRs intact.
4. **Developability** — runs TAP and a liability scan, then fixes issues one at a time.
5. **Diversify and select** — generates a candidate pool, screens it for binding risk, and picks the final set.

Throughout, **binding comes first**: CDRs and the paratope are protected, and
every generated residue is re-checked.

## Integrated tools

AbI installs and drives the following tools. Exact versions are pinned in
`pyproject.toml` and `uv.lock`.

| Purpose | Tool | What it does |
|---|---|---|
| **Numbering and annotation** | ANARCI | IMGT / Chothia / Kabat numbering, chain type, species, germline |
| | ANARCII | alignment-free ML numbering |
| | SCALOP | canonical CDR conformation class |
| **Humanness and humanisation** | Humatch | CNN humanness per chain and paired; germline-targeted humanisation |
| | Hu-mAb | per-V-gene Random-Forest humanness (optional, OPIG-internal) |
| **Developability** | TAP | five developability metrics against clinical-stage therapeutics |
| **Structure** | ImmuneBuilder (ABodyBuilder2) | Fv structure prediction with per-residue error |
| | Paragraph | paratope prediction |
| | ITsFlexible | CDR-loop flexibility |
| **Sequence design and generation** | AbLang | single-chain language model; restores truncated residues |
| | AbLang2 | paired VH/VL language model; scores and proposes residues |
| | LICHEN | generates a light chain for a given heavy chain |
| | p-IgGen | paired generative model |
| | AntiFold | inverse folding against the antibody's own structure (DTU) |
| **Repertoire search and clustering** | KA-Search | nearest neighbours in OAS |
| | SPACE2 | structural clustering of candidates |

Please cite the original tools alongside AbI when you use their results.

## Advanced usage

The tools are plain Python and need no AI model, so you can drive them from
your own agent, a script, or the command line. You need Python 3.11+ and git:

```bash
git clone https://github.com/oxpig/AbI.git && cd AbI
```

```bash
python3 abi_setup.py
```

Model weights download on first use (`--fetch-weights` gets them all now), and
the OAS database only when asked for (`--oas-tier small`).
`python3 abi_setup.py --check` reports on an existing install without changing it.

### Available interfaces

**MCP server** — `abi_mcp.py` serves every tool over stdio, with argument
schemas and usage notes, plus the `abi://reference` resource:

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

**Command line** — JSON on stdout, exit code 1 on failure:

```bash
.venv/bin/python -m abi_cli list
```

```bash
.venv/bin/python -m abi_cli run_tap --heavy QVQ... --light DIQ...
```

**Agent instructions** — `.claude/skills/` holds the workflow as plain
Markdown. It is written for Claude Code but is mostly framework-neutral, and
`tests/baseline_benchmark_prompts.md` lets you measure how well another model
follows it.

---

## Development

The `ab-conduct` skill = agent behaviour (`CLAUDE.md` only points at it). `abi_reference.md` = Core Principles + the
optimisation workflow. `abi_signatures.md` = the tool catalog.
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
Model weights (2.1 GB) download when each tool first runs, and the OAS database
(2.8 GB) only when you ask for it. Useful flags:

| Flag | Why |
|---|---|
| `--check` | report only, change nothing; runs the full check, including TensorFlow and a structure prediction. Also `/abi-doctor` |
| `--fetch-weights` | download every model weight now rather than on first use — do this on a cluster, from a login node |
| `--extra cpu` | force the CPU environment on a machine that has a GPU |
| `--oas-tier none\|tiny\|small\|full` | how much of OAS to fetch (default `none` — only KA-Search needs it) |
| `--env-dir PATH` | build the environment somewhere else — see *Where the environment and the downloads go* |
| `--cache-dir PATH` | keep model weights and the OAS database somewhere else; moves what is already there |

### Optional dependencies

Two assets are OPIG-internal and have no public source. `run_humab` needs both:

| Asset | Blocks | Effect elsewhere |
|---|---|---|
| SAbBox Singularity image | `run_humab` | none by default — humanness uses Humatch, and Hu-mAb is opt-in |
| Hu-mAb Random-Forest models | `run_humab` | as above |

Inside OPIG, point at the shared copies in `~/.config/abi/config.json` and both
work:

```json
{
  "assets": {
    "sabbox_image": "/path/to/sabbox.sif",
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
| the environment (AbI's software) | about 4 GB on CPU, 9 GB on GPU | `.venv` beside the code for a clone; `${CLAUDE_PLUGIN_DATA}` for the plugin (**not** the plugin root, which a version update replaces) |
| the downloads (model weights, the OAS database) | 2.1 GB, plus the OAS tier you fetch | `~/.cache/abi` |

`/abi:setup` asks with buttons; `python3 abi_setup.py` in a terminal asks at the
prompt, and Enter accepts the proposal. Run without a terminal, setup takes the
proposals. To answer up front, pass `--env-dir PATH` and `--cache-dir PATH`.

Reasons to choose another place: a home directory with a small quota (setup counts
a CephFS quota in the free space it shows; other quotas, such as NFS or Lustre
ones, it cannot see, so the real room there may be less), a home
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

### OAS database tiers (recommended: `small`)

The tiers differ in **coverage**, not just size. `tiny` holds human heavy chains
only, so `species=` is inert and `chain="Light"` fails outright against it:

- tiny, 10M seqs, 260 MB
- small, 86M seqs, 2.8 GB — the recommended tier: the smallest that gives representative results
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
| Linux + NVIDIA | verified: setup 5/5, every tool except Hu-mAb |
| Linux CPU-only | verified: setup 5/5, every tool except Hu-mAb |
| macOS (Apple silicon) | works: CPU only (no GPU is possible there). Needs macOS 14 or later and the Xcode command-line tools (`xcode-select --install`) |
| Windows | untested |

### Skills

`ab-conduct` holds the operating rules and is loaded before any tool runs;
every other skill opens by loading it. Pipeline skills: `ab-optimization-intake`,
`ab-opt-validate`, `ab-opt-humanize`, `ab-opt-developability-fix`,
`ab-opt-diversify`, `ab-diversity-select`. Standalone skills: `ab-characterize`,
`ab-structure-analysis`, `ab-search`, `ab-visualize`.

### CPU-compatible tools

Run without a GPU: `anarci_number`, `check_liabilities`,
`suggest_liability_fixes`, `mutate_sequence`, `run_scalop`, `run_paragraph`,
`run_itsflexible`, `run_kasearch`, `ablang_restore`.
GPU recommended: `humatch_classify`, `humatch_humanise`, `predict_structure`,
`run_tap`, `run_antifold`, `ablang2_score`, `run_lichen`, `run_piggen`.
`run_humab` runs inside the OPIG-internal SAbBox container.
Full signatures, VRAM and runtime are in `abi_signatures.md`.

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
