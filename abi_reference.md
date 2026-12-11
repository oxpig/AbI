# AbI Quick Reference

## Environment Setup

**Project directory:** `$AbI_HOME` (see *Paths & Portability* in `CLAUDE.md`).
Installed: Humatch, ANARCI, ANARCII, ImmuneBuilder, AntiFold, AbLang, AbLang2, LICHEN, p-IgGen, SPACE2, Paragraph, SCALOP, KA-Search, pandas, numpy.
TAP runs natively from the `tap-developability` package (BSD-3-Clause, open-sourced 2026-12-01). No container.

## Output Directory — DO THIS FIRST

```bash
AbI_HOME="${AbI_HOME:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
RUN_DIR="$AbI_HOME/outputs/claude_code/<case_name>_$(date +%Y-%m-%d_%H%M)"
mkdir -p "$RUN_DIR" && cd "$RUN_DIR"
```
All tool outputs land here. Tell the user the path at the start.

`lessons.json` sits here too, beside `state.json`: what this campaign found
out about its antibodies. Read it whenever you read `state.json`. At the end
of a run, offer any new finding and write only what the user approves;
`ab-conduct` says what qualifies.

## How to Call Tools

All tools are Python functions in `claude_agent.py`. From the run dir:
```bash
cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -c "from claude_agent import ..."
```
**Tools can take time on CPUs** (TAP, AntiFold, ImmuneBuilder ~1-10 min). Do not set aggressive timeouts.

`run_tap` also returns `models`: the annotated model TAP wrote per antibody,
plus its patch residues parsed out (charge, hydrophobicity, CDR membership).
To look at them rather than read them:

```bash
python -m abi_report --patches <tap_output_dir> -o patches.html
```

That renders the five flags against TAP's own thresholds and the patch
residues on the structure, so an amber PNC points at the residues that caused
it. Self-contained HTML; read-only against the run.

The same functions are also reachable without an agent, which is what to reach
for when scripting many sequences or running inside a cluster job:
`python -m abi_cli <tool> --flags` (JSON on stdout, exit 1 on failure) and
`python -m abi_mcp` (MCP over stdio). Both derive their tool list from those
signatures via `abi_tools.py`.

## Tool Signatures

In `abi_signatures.md`, beside this file: all 20 tools with their arguments,
returns, GPU/runtime cost and usage notes. **Read it before the first tool
call** — not at session start. Everything below is needed on every task;
the signatures are needed only for the tools a task actually runs.

---

## Core Principles

These rules override all other guidance. Follow them in every optimization. They
apply across every phase and stay loaded the whole run; the per-phase skills cite
them by number rather than restating them.

### 1. CDR Conservation — Protect Binding

CDRs define antigen binding specificity. **Do NOT modify CDRs unless there is a specific reason.**

- **Default behavior:** Preserve all CDR residues exactly. Framework-only humanization is the baseline.
- **When CDR edits are justified:** (a) a liability motif sits inside a CDR, or (b) TAP diagnostics confirm a CDR is driving an amber/red flag (charge, hydrophobicity).
- **When CDR edits are needed:**
  1. Run `predict_structure` → `run_paragraph` first to identify paratope residues. **Never mutate paratope positions.**
  2. Cap at **1-2 mutations per CDR**. Reject variants with more.
  3. Run `run_scalop` before and after — same canonical form = structure preserved, different = higher risk.
  4. Prefer conservative substitutions (e.g., N→Q, D→E, M→L).
- **CDR-H3** carries the highest binding risk — modify only as a last resort for significant TAP problems.
- **AntiFold on CDRs is NOT a default step.** Only use it when a specific CDR is confirmed as the source of a TAP flag, and framework compensation was insufficient.

### 2. One Fix at a Time
Apply mutations ONE AT A TIME and re-score after each. Batch mutations make it impossible to identify which change caused problems.

### 3. Validate Everything
Always use tools to perform analysis. Never fabricate or estimate results. Report all tool failures with error messages.

### 4. Generated Residues Are Not Final
A residue introduced by humanisation, LICHEN, AbLang2, or AntiFold is a *candidate*, not a commitment. If a generated mutation shows antigen-binding risk (caught at either Step 5 touchpoint — the seed-level check before generation, or the structural binding-risk screen before selection), you are free — and expected — to change it again: re-roll it with AbLang2 at that single position, or revert it to the original/seed residue with `mutate_sequence`. **The tool that introduced a residue does not own it.** This holds even when the residue was added for humanness (Humatch) or co-optimised by LICHEN — humanness is one objective among several, and binding comes first. Keeping *some* candidates with the original generated residue is fine, but whenever a lower-risk alternative exists, the final set should include it, so the user chooses among genuinely different solutions at that position.

### 5. No Universal Fix
A single mutation must never become universal across the output set without a proven search. This applies to ANY edit — a TAP/charge fix, a humanness (CNN_P/CNN_H/CNN_L) fix, a liability fix, or any single edit tempting to make a mandatory "base" carried by every candidate. The moment one specific mutation is on its way to appearing in *every* final, STOP and:
1. **Prove it is necessary before making it universal.** Generate a small probe pool that does NOT contain the candidate edit and score the relevant goal (e.g. for a CNN_P fix: take the seed *without* the edit, apply 1–3 *other* framework edits, run `humatch_classify`, and see whether any combination also clears the threshold). A single humatch-/humanise-endorsed edit is a *candidate*, not a mandate (Core Principle #4) — the tool that proposed it does not own that position.
2. **If alternatives exist, distribute them.** Build a subset of finals that meet the goal via a *different* mechanism, so the set does not uniformly depend on one residue. The user should see genuinely different solutions at that position, not N copies of one.
3. **If — and only if — a genuine search finds no alternative**, you may carry the edit on all candidates, but you MUST log the search you ran (what you tried, what scores it produced) and state explicitly that the universal edit is *proven necessary*, not assumed. An unsearched universal edit is a workflow violation even when it is individually safe and effective.

---

## Gated Optimization Workflow (the spine)

**When this applies.** A campaign — a request that ends in a set of candidates
to choose between. The phase skills belong to a campaign and are not loaded
outside one: a request naming a single thing ("humanize this", "check
developability") is an ordinary tool call, reported and followed by an offer
of the campaign rather than by the start of one. See `ab-conduct`.

Each step gates the next — do NOT skip ahead. Walk them in order. **Each phase's
full procedure lives in its own skill**, loaded only while that phase is active;
this spine holds only the order, which skill to load, and the exit gate that must
be recorded in `state.json["gates"][<phase>]` before advancing. Do not move to the
next phase until the current phase's gate object is present in `state.json`. The
Core Principles above apply across every phase.

### Phase checkpoint (applies at EVERY phase boundary)

The exit gate is the agent's own check. It is **not** enough on its own: after a
phase's gate is satisfied and BEFORE loading the next phase's skill, put a human in
the loop. This is the default behavior; it is turned off only when the user opted
into an unattended run (`intake_config["phase_checkpoints"] == false`).

At every phase boundary (unless unattended):
1. **Present** to the user a concise summary of what the phase produced (a few
   lines — the key results, not raw tool dumps) together with the exit-gate
   evidence object from `state.json["gates"][<phase>]`.
2. **Ask** via AskUserQuestion — one question, three options:
   - **Approve** → load the next phase's skill and continue.
   - **Revise** → the user names what to change; adjust *within the current phase*
     and re-present (go to 1 — do NOT advance).
   - **Redo** → rerun the current phase from the start (e.g. different parameters).
3. **Advance only on Approve.** Never load the next skill while the checkpoint is
   unresolved.

When `phase_checkpoints == false`, still post the one-line phase summary but
auto-advance on gate pass without blocking. The checkpoint is *between* phases; it
never replaces a phase's own in-skill mandatory gates (intake questions, the
diversify 3-question hard gate, the selection-intent question).

### Step 0 — Intake
Load the **`ab-optimization-intake`** skill. Collects campaign-level requirements
(objective, output count, diversity profile, V-gene breadth, mutation budget vs
parental, minimum pairwise difference, force/exclude tools) via AskUserQuestion →
writes `state.json["intake_config"]`. Skip only what the user already stated, or
entirely if the user says "use defaults". Do NOT start any tool until
`intake_config` is recorded. **Gate:** `intake_config` present. → then the **Phase checkpoint**.

### Step 1 — Validate
Load the **`ab-opt-validate`** skill. Numbers both chains with
`anarcii_number` (the default and the authority) and takes species /
germlines from `anarci_number` alongside it.
**STOP** if `is_antibody=false` (not a variable domain) or chain_type is A/B (TCR).
Restores INCOMPLETE chains; generates a missing chain if only one is given.
**Gate:** `gates.validate` — both chains confirmed antibody, none INCOMPLETE. → then the **Phase checkpoint**.

### Step 2 — Humanize
Load the **`ab-opt-humanize`** skill. Score humanness with **Humatch** — the
current model and the default for this phase. Confirm the acceptance threshold
with the user (suggest CNN ≥ 0.8 per chain) rather than assuming one, humanize
the chains below it, and build framework diversity across therapeutic V-gene
families. **Hu-mAb is optional and off unless the user asks for it by name**; it
is the older tool and needs OPIG-internal assets. Do NOT run liabilities or TAP
yet. **Gate:** `gates.humanize` — every kept variant clears the agreed threshold
on both chains; free-Cys audit clean. → then the **Phase checkpoint**.

### Any time — Visualise
Load the **`ab-visualize`** skill to render a run as one self-contained
`report.html`: candidate table, substitutions by structural risk, and the
structures superposed on the parental. `ab-diversity-select` calls it at the end
of every selection, so a completed run always has one. It discovers runs by
schema rather than filename, so it also works on older runs in `outputs/`.

### Steps 3-4 — Assess developability & fix
Load the **`ab-opt-developability-fix`** skill. Run `run_tap` + `check_liabilities`
on each humanized variant, then fix in priority order: directed liability fixes →
framework-compensatory TAP fixes → CDR fixes (last resort), one fix at a time,
re-scoring after each (Core Principle #2). **Gate:** `gates.developability_fix` —
liabilities reduced (or each un-fixed one logged with a reason); every diagnosed
TAP flag has a fix plan; no fix made universal without a Core Principle #5 search. → then the **Phase checkpoint**.

### Step 5a — Diversify
Load the **`ab-opt-diversify`** skill. **HARD GATE — ask the three diversity
questions (which regions / ranking preference / cross-pair) BEFORE running any
diversity tool** and write `diversity_config` to `state.json`. Over-generate
(≥ 2× N) across ALL humanized variants using LICHEN + AbLang2 masking (both
mandatory), run the seed-level and structural binding-risk screens, and work
through the reflection checkpoint. **Gate:** `gates.diversify` — `diversity_config`
set (user-approved), pool ≥ 2× requested, ≥ 2 diversity tools used, reflection
checkpoint passed. → then the **Phase checkpoint**.

### Step 5b — Select
Load the **`ab-diversity-select`** skill. Cluster the filtered pool and pick the
final N (structure-aware: interface / CDR-supporting roles from side-chain
contacts), enforcing the per-candidate justification for every retained amber/red
TAP flag. **Gate:** `gates.select` — exactly N returned (≥ 5 if unspecified),
ranked best-first, each amber flag justified per-candidate. → then the **Phase checkpoint** (final: present the delivered set for sign-off).

See **Iterative Optimization Loop** below for when to loop back vs stop.

---

## CDR & IMGT Positions

- CDR1: 27-38, CDR2: 56-65, CDR3: 105-117
- Verniers: 4, 27-36, 41, 42, 52, 53, 55, 84, 94, 118
- CDR-H3 is most critical for antigen binding — highest risk to modify

## AbLang vs AbLang2

| Feature | AbLang | AbLang2 |
|---------|--------|---------|
| Input | Single chain | Paired VH/VL |
| Focus | Germline-biased | NGL-focused |
| Best for | Restoring missing/truncated residues | Scoring mutations, comparing variants |

## Output Format

Save results as `results_<case_name>.csv` with this exact header:
```
name,VH,VL,source,CNN_H,CNN_L,CNN_P,TAP_L,TAP_PSH,TAP_PPC,TAP_PNC,TAP_SFvCSP,liabilities_H,liabilities_L,ABB_confidence,mutations_from_original,CDR_edits_H,CDR_edits_L,binding_risk
```

**Every column is mandatory for every row.**

| Column | Source | Values |
|--------|--------|--------|
| name | you assign | Short name (e.g., "Original", "Humanized_hv3", "AntiFold_FW_v2") |
| VH, VL | sequence | Full amino acid sequences |
| source | you assign | Tool that produced it (e.g., "input", "humatch_humanise_hv3", "liability_fix") |
| CNN_H/L/P | humatch_classify | Float 0.0-1.0 |
| TAP_* | run_tap | "green", "amber", "red", or "N/A" if not run |
| liabilities_H/L | check_liabilities | Integer count |
| ABB_confidence | predict_structure (mean_bfactor) | Float. Run on every final candidate. |
| mutations_from_original | you compute | Integer VH+VL mutations vs Original |
| CDR_edits_H/L | you compute | Integer CDR mutations per chain vs Original |
| binding_risk | you assess (set from the Step 5 structural binding-risk screen) | "none", "low", "moderate (reason)", "high (reason)" — e.g. "moderate (FW mutation at IMGT 84 contacts CDR-H3, 4.1 Å)" |

**Instructions:**
- Include ALL candidates evaluated (not just best)
- First row = original input sequence
- Rank best-first (row 2 = top pick)
- Always include candidates that preserve all CDRs (framework-only changes)
- Print brief text summary of top 2-3 candidates and why
- Save optimization_log.txt as a detailed step-by-step journal: for each action, log what you did, what tool you called (with key parameters), what the result was, what you concluded, and what you decided to do next. Include failed attempts and reasoning for why you moved on. This is a lab notebook, not a summary.

## Behavioral Rules

- Always use tools. Never fabricate results.
- Report all tool failures with error messages.
- When the user requests N candidates, return exactly N. Otherwise, provide at least 5 diverse candidates. Always rank with rationale.
- Report CDR changes: which CDRs, how many residues, why.
- Justify every selection with criteria.
- Every response ends with: **Summary:** [2-3 sentence summary]

## Workflow Tips

- TAP results may be nested under "Fv1" key — handle both formats
- FASTA sequences span multiple lines — concatenate after header. If contains `/`, split: `heavy, light = sequence.split('/', 1)`
- When any tool returns a file path, read it — responses may be truncated
- When `run_antifold` returns, score ALL variants with `humatch_classify` before selecting
- Use sequences exactly from tools. If you change anything, report what and why.

## Iterative Optimization Loop

**Cycle:** Assess → Improve → Evaluate → Decide

Before stopping, ask yourself:
- Did I meet the user's targets?
- Did I try at least 2 different approaches if the first didn't fully succeed?
- Did I evaluate ALL generated variants?

**Stop when:** Goals met, no improvement after 2 consecutive attempts, or 5 rounds reached.
**Continue when:** Scores below targets, only tried one approach, promising candidates found.

---

## General Task Guidance

When the request is NOT optimization, do NOT follow a fixed pipeline.
Work collaboratively:

1. **Understand the goal** — Ask if unclear.
2. **Plan first, then ask in a box** — Before running any tool, write out the plan: what you intend to do, which tools in which order, the non-trivial parameters, and what each step produces. Then ask for approval with `AskUserQuestion` (approve / revise / cancel), plus a second multi-select question listing the tools whenever the plan involves more than 2 of them.
3. **Suggest relevant tools** — Present options with brief explanations. Let the user choose.
4. **Run and interpret** — Execute the approved plan via operators, explain what results mean, flag concerns.
5. **Suggest next steps** — As options, not actions.

If the plan changes mid-task (a tool fails, a result redirects the work, a new step becomes necessary), state the revised plan and ask again before continuing.

### Rules

- Always present a plan and get user sign-off (via `AskUserQuestion`) before the first tool call.
- Always validate sequences with `anarcii_number` first; `anarci_number`
  alongside it supplies species and germlines.
- Always use tools — never guess results.
- Interpret results for the user — don't just dump tool output.
- Log what you did and why.
