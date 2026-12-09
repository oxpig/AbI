---
name: ab-diversity-select
description: >-
  Select a structurally-validated, maximally-diverse subset of antibody
  candidates from a results CSV (e.g. results_case_N.csv). Use when asked to
  pick N diverse antibody sequences, cluster antibody candidates by similarity,
  choose the best of similar candidates, validate amino-acid substitutions
  against a reference, or "sort/select the candidates this way" referring to
  prior diversity-selection work. FIRST asks the user (via AskUserQuestion) which
  selection axis matters — structural diversity, distinct mutations, mutation-count
  spread, or best-score-first — and records it to state.json["selection_config"],
  rather than assuming clustering. The DEFAULT (structure-aware) mode decides VH-VL
  interface and CDR-supporting (Vernier) residues PER STRUCTURE from side-chain
  heavy-atom contacts (no hardcoded position list, no rSASA, no paratope test),
  scores substitution risk by where the side chain actually points, clusters by
  VH+VL Hamming distance, keeps the structurally-best representative of each
  cluster, and emits a text report, CSVs, and a ready-to-open PyMOL session that
  colours each changed side chain by its structural role.
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Antibody diversity selection & substitution validation

**Before the first tool call in this skill**, load the paths — a session
started in the user's own folder does not otherwise know where AbI lives,
and this is the only line that works for both a cloned repository and a plugin
install:

```bash
. ~/.config/abi/env.sh      # sets $AbI_HOME and $AbI_PYTHON
```

If that file is missing, AbI has not been set up on this machine: say so
and point at `/abi-setup` rather than guessing a path.


Takes a results CSV (one antibody per row: `name, VH, VL, source, CNN_H, CNN_L,
CNN_P, ABB_confidence, mutations_from_original, ...`) plus per-candidate
structures, and produces a structurally-validated, maximally-diverse subset.

There are two modes. **Prefer the structure-aware mode whenever per-candidate
PDBs exist** — it is the one we settled on and the one this skill defaults to.

---

## Selection intent — ask the user what matters (do this FIRST)

Structural clustering is the DEFAULT axis, **not the only one**. Before selecting,
confirm what the user wants the final N to actually represent — do NOT assume
clustering. If `intake_config` already captured a selection preference, confirm it
rather than re-asking; otherwise ask once with **AskUserQuestion**.

Ask: *"What should the final N candidates prioritize? (pick the primary axis)"*
- **Structural diversity** (Recommended default) — distinct CDR/framework
  conformations; the structure-aware clustering below. Best when you want
  genuinely different binding-relevant *shapes*.
- **Distinct mutations** — maximize coverage of *different* mutated
  positions/residues across the set; avoid N candidates that share the same
  edits. Best when you want different *solutions*, not different shapes.
- **Mutation-count spread** — deliberately span a range of
  `mutations_from_original` (some near-parental, some more edited), so the user
  can trade closeness-to-parental against optimization.
- **Best-score-first** — rank by the primary objective (CNN_P / all-green TAP)
  and take the top N; diversity is secondary.
- (Other — e.g. spread across VL V-gene family, or must include specific
  positions.)

Also confirm N and, for a close+diverse split, the breakdown (default from
`intake_config.n_output` / `split`). State the chosen axis to the user before
running (surface-parameters rule). Record to `state.json["selection_config"]`:

```json
"selection_config": { "axis": "structural|distinct_mutations|mutation_count_spread|score_first", "secondary": null, "n": N, "split": null }
```

**How each axis realizes the pick.** All operate on the scored results CSV, all
still respect `min_pairwise_diff` and `max_mut_from_parent` from `intake_config`,
and none may drop below the humanization baseline (see Final N filtering below):
- **structural** → run `structural_pipeline.py` as documented below (unchanged).
- **distinct_mutations** → greedily pick candidates that maximize the union of
  distinct `(chain, IMGT, aa)` substitutions vs parental — each new pick adds the
  most not-yet-covered mutations. Inline Python over the CSV; no script change.
  Break ties toward lower-risk positions using the structural role tags
  (`roles.json`) when structures exist.
- **mutation_count_spread** → bucket the pool by `mutations_from_original` into
  bands (e.g. 1-3 / 4-7 / 8+) and sample N across bands per the requested profile.
- **score_first** → sort by the primary objective, take the top N subject to
  `min_pairwise_diff`.

The structure-aware mode below is still the engine for the `structural` axis and
produces the interface/CDR risk tags used as tie-breakers by **every** axis —
so run it (or at least its role scoring) regardless, and always emit the
structural role report so the user sees each pick's substitution risks.

---

## Structure-aware mode (DEFAULT) — `structural_pipeline.py`

### Why
The VH–VL interface is a **chain–chain packing** surface; over-mutating it risks
the two chains pairing stably. Which residues are *actually* at that interface (or
propping up the CDR loops) is a property of the 3-D structure — **not** a fixed
IMGT list and **not** something solvent accessibility (rSASA) can tell you (a
residue buried in its *own* domain core has low rSASA yet is irrelevant to VH–VL
packing). So roles are decided from contacts in the structure.

### How roles are decided (per substituted position)
Using **side-chain heavy atoms** (structures may carry hydrogens — they are
ignored), measured on BOTH the reference WT side chain and the candidate mutant
side chain (closer contact wins, cutoff `CUT`, default 4.5 Å):

- side chain within `CUT` of the **partner chain** → `interface` → **stability risk**
- else within `CUT` of a **CDR loop** (IMGT 27-38/56-65/105-117, both chains) →
  `cdr` → Vernier-type **binding risk**
- else → `none` (contacts neither; includes own-core-buried) → **low risk**

A substitution is **risky-critical** iff it is a risky chemistry change (charge
flip / hydrophobic↔hydrophilic / extreme small↔large size) AT an `interface` or
`cdr` position. The structurally-best representative of each VH+VL-Hamming cluster
is the one with the fewest risky-critical subs (interface weighted ×3, cdr ×2),
then lowest crit_risk, total risk, then highest CNN_P, then fewest mutations.

### Inputs
- a results CSV (as above),
- `STRUCT_DIR` with one **IMGT-numbered** PDB per candidate named `<name>.pdb`
  (chains `H`/`L`), and
- `PARENTAL_PDB`, the reference structure (IMGT-numbered, chains `H`/`L`).
Predict any missing structures with `execute_predict_structure` first.

### How to run
1. Create a run dir under `outputs/claude_code/` and `cd` into it.
2. Copy `config_structural_template.py` from this skill folder to `config.py` in
   the run dir and edit it (`CSV`, `REF_NAME`, `STRUCT_DIR`, `PARENTAL_PDB`,
   `N_SELECT` or `SPLIT`, `GATE`, `CUT`, `PYMOL_BASE`, `TITLE`).
   - `PYMOL_BASE` is the path **where the user will open the structures locally**
     (e.g. a Windows path); it is written verbatim into the `.pml` so the session
     loads from there. Use forward slashes.
3. Run (do NOT copy the script — point at it in the skill folder):
   ```bash
   AbI_HOME="${AbI_HOME:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
   . ~/.config/abi/env.sh
   PATH="$(dirname "$AbI_PYTHON"):$PATH" \
   PYTHONPATH="$AbI_HOME" \
   "$AbI_PYTHON" \
     "$AbI_HOME/.claude/skills/ab-diversity-select/structural_pipeline.py"
   ```
   `PATH` must include the venv bin so ANARCI finds `hmmscan`.

### Outputs (run dir)
- `validation_report_structural.txt` — role rules, per-cluster membership, final
  selection table, and per-candidate the interface/cdr substitutions with their
  measured `d_partner` / `d_cdr`.
- `selected_structural.csv` — chosen candidates with `n_interface`, `n_cdr_support`,
  `crit_risk`.
- `roles.json` — per-candidate per-position `{ref,new,role,risky}` (drives the PyMOL).
- `selection_structural.json` — selection + the structure-derived interface / cdr
  position lists.
- `case_substitutions.pml` — PyMOL session (see below).

### PyMOL session
Loads the parental + all candidates, **`super`-aligns** them (structure-based, so
divergent frameworks overlay correctly), shows everything as cartoon, and draws
each candidate's substituted side chains:
- **red sticks** = risky sub contacting the **VH–VL interface** (stability risk)
- **orange sticks** = risky sub contacting a **CDR loop** (Vernier/binding risk)
- **yellow sticks** = risky sub contacting **neither** (points away, low risk)
- **light-green lines** = all other (non-risky) changes (de-emphasised)
- **blue cartoon** = CDRs (every structure)
- gray transparent cartoon = parental; at a candidate's interface (red) positions
  the parental **original** side chain is shown as thick light-gray sticks for
  direct comparison.
Navigate with `only <name>` or `cyc <i>` in the PyMOL command line. Change the
data location by editing the single `BASE = ...` line at the top of the `.pml`.

---

## Legacy sequence-only mode — `pipeline.py`

Use only when no structures are available. Identical clustering/selection but the
critical-region tags come from **fixed IMGT lists** (Vernier 4,27-36,41,42,52,53,
55,84,94,118; DE-loop 81-89; a canonical VH-VL interface list) rather than from the
structure, and it has no PyMOL output. It also emits dendrogram / heatmap / MDS
figures. See `config_template.py`. **Caveat:** the fixed interface list is generic
and not validated per target — it will both miss real interface residues and flag
positions whose side chains point away. Prefer the structure-aware mode.

---

## Final N filtering & output (Step 5b)

This skill owns final-set gating for the gated optimization workflow. After the
structure-aware selection above, apply:

**Filtering rule:** Only include final candidates that are equal to or better than the best humanized variant (from Step 2) across key metrics (TAP flags, liabilities, binding risk). Discard any candidate that regresses below the humanization baseline. Candidates with `binding_risk = "high"` should only be included if the user requested de novo generation or a serious CDR problem justified it.

**Per-candidate justification gate.** Before saving the final CSV, for *every* amber/red TAP flag in your final set you MUST log in `optimization_log.txt`:
1. The flag (e.g., `PPC=amber`) and which candidates carry it.
2. The baseline humanized variant that was clean on this flag (cite by name, e.g., *"hv1_kv1 was all-green on PPC"*).
3. The specific reason this amber candidate was kept over substituting in a pool member that's all-green on this flag — e.g., *"no all-green alternative in pool with VL_family=kv3 representation."*

A blanket *"PPC is clinical-acceptable"* is not sufficient. The justification must be candidate-specific and reference what was actually checked in the pool. If you cannot satisfy points 2 and 3, the candidate must be replaced with a pool member that is all-green on that flag (run another TAP batch per the iterative rule in `ab-opt-diversify` if the current pool has no green alternative).

When the user requests N candidates, return exactly N (ranked best-first). When no specific count is requested, provide at least 5 diverse candidates, ranked with rationale. Write the results CSV per the reference's Output Format.

## Offer the report with the final candidates

This is the last phase, so the run can end with something the user can look at
and send on. **Ask whether they want it — do not render it unasked.** Put the
question with the final set, through `AskUserQuestion`:

> **Question:** "Render a report for these candidates?" · **header:** `Report` · **multiSelect: true**
> - *"Candidate report — the table, each substitution coloured by structural risk, and every candidate superposed on the parental in 3D"* (recommended)
> - *"TAP patch map — all the antibodies' five flags side by side, and the residues behind each flag"*
> - *"No report — the CSV is enough"*

Load **`ab-visualize`** and build only what they picked:

```bash
cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -m abi_report "$RUN_DIR" -o report.html --roles roles.json
cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -m abi_report --patches "$TAP_OUTPUT_DIR" -o patches.html
```

Pass `--roles roles.json` in structure-aware mode — without it the page loses
the risk colouring, which is most of why it is worth looking at. Add
`--ref <parental name>` when `config.py` did not name one.

Report what the command says it could not do (missing PDBs, no parental row)
rather than presenting the report as complete. Then send the file and say in
two or three sentences what is worth looking at — `ab-visualize` says which.

Ask this even under `phase_checkpoints=false`: an unattended run skips the
mid-run pauses, not the question about what to produce at the end.

## Exit gate

This is the final phase. Before reporting to the user, confirm and write to
`state.json["gates"]["select"]`:

```json
"select": {
  "selection_axis": "structural|distinct_mutations|mutation_count_spread|score_first",
  "returned_count": N,
  "requested_count": M,
  "amber_flags_justified": true,
  "all_finals_meet_baseline": true,
  "report": "report.html",
  "notes": "why this axis; how the N were chosen; any amber flag retained and its per-candidate reason"
}
```

Do NOT finalize unless exactly N candidates are returned (≥ 5 if unspecified),
each ranked best-first, every retained amber/red TAP flag has a candidate-specific
justification, and no final regresses below the humanization baseline.

This is the final phase: run the spine's **Phase checkpoint** as a delivery
sign-off — present the final set + this gate object to the user for approval
(this one runs even under `phase_checkpoints=false`, since it's the end-of-run
hand-off, not a mid-run pause).

## Notes (both modes)
- Ask the user for `N_SELECT` / the close-diverse split if not specified.
- Gate: `soft` keeps all and ranks (use vs a murine parental, where almost every
  framework residue changes by design); `hard` drops candidates with a risky
  interface substitution (use when the reference is an already-optimized seed).
- Positional comparison assumes framework-only, equal-length, no-indel candidates
  — verify (CDRs preserved).
- Near-identical "close" candidates cluster tightly — report the within-close
  pairwise distances honestly rather than implying false diversity.
- Substitutions vs a murine parental are humanization edits — flag property
  changes but do not call them engineering defects.
