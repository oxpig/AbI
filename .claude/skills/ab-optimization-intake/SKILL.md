---
name: ab-optimization-intake
description: >-
  Interview the user for campaign-level requirements at the START of a full
  antibody optimization campaign, before running any tool. Use when the user
  asks to optimize or improve an antibody end to end, asks for a set of N
  candidates, or starts the gated optimization workflow, and has not already
  specified the campaign parameters. Do NOT use it for a request naming one
  phase -- "humanize this", "check developability", "diversify these" -- which
  runs that phase's skill directly; a campaign is what ends in a ranked
  candidate set, and only a campaign needs these answers. Gathers (via the AskUserQuestion tool) the optimization
  objective, number of output candidates, diversity profile, V-gene breadth,
  mutation budget vs the parental, minimum pairwise difference between outputs,
  any tools to force-use or exclude, and whether to checkpoint after each phase or
  run unattended. Writes the answers to state.json["intake_config"] so the rest of
  the workflow respects them.
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Antibody optimization intake

Collect the user's campaign-level requirements **before** Step 1 of the gated
optimization workflow. This skill only gathers and records requirements — it
does not run any antibody tool.

## When to run

- The user asks to optimize / humanize / improve / develop / diversify an
  antibody, OR explicitly starts the gated optimization workflow.
- Run this BEFORE `anarci_number` / Step 1. It is a Step 0.

## When to skip / shorten

- If the user already stated some parameters in their request (e.g. "give me 10
  diverse humanized variants, keep CDRs"), do NOT re-ask those. Only ask the
  gaps.
- If the user says "use defaults" (or similar), skip the questions entirely and
  write the documented defaults to `state.json["intake_config"]`.
- This is a one-time intake per task. If `intake_config` already exists in
  `state.json` for this run, do not re-ask — resume.

## How to ask

Use the **AskUserQuestion** tool. Batch the questions into calls of **at most 4
questions each** (the tool also allows up to 4 options per question). Every
question has an automatic "Other" escape hatch — rely on it for custom numeric
values. Mark recommended defaults with "(Recommended)" as the first option. Skip
any question the user already answered in their opening request — that frees slots,
so the interaction-mode question below usually fits into Call 1 or Call 2; only add
a short third call if both are full.

State one line to the user before each AskUserQuestion call naming what you're
collecting (per the CLAUDE.md "surface non-trivial parameters" rule).

### Call 1 — goals & scale

1. **Objective** (header `Objective`, multiSelect=true) — "What should this
   optimization prioritize? (select all that apply — they can be combined)"
   - Humanness (immunogenicity)
   - TAP flags (developability)
   - Liabilities (motifs)
   - Preserve binding (CDR/paratope)

2. **Output count** (header `Output N`, single) — "How many final candidates
   should I deliver?"
   - 10 (Recommended)
   - 5
   - 20
   - (Other = custom integer)

3. **Diversity profile** (header `Diversity`, single) — "What diversity profile
   for the output set?"
   - Balanced (Recommended)
   - Close to parental (minimize changes)
   - Maximally diverse (span frameworks / V-genes)
   - Close + diverse split (some near-parental, some exploratory)
   - (Other = custom profile — auto-offered by the tool)

4. **V-gene breadth** (header `V-genes`, single) — "Which human V-gene
   framework should humanisation aim at?"
   - Humatch's default — it picks the nearest V-gene itself (Recommended):
     the fewest framework edits and the closest result to the parental
   - Standard therapeutic set: hv1/hv3/hv4 + kv1/kv3
   - Maximize across all viable families
   - (Other = name specific families, e.g. "hv3 + kv1 only")

   **Default goes first and is the recommendation.** It is what
   `humatch_humanise` does with no `target_gene_H` / `target_gene_L`, and it is
   always the nearest thing to the parental; the family sets deliberately move
   further away, for breadth. Anyone who wants that will say so.

   Record it as `vgene_breadth`: `"default"`, `"standard"`, `"max"`, or the
   named families in `vgene_families`. `ab-opt-humanize` reads exactly these,
   and `"default"` means it runs the auto-selected gene and stops — so the
   token has to match.

### Call 2 — constraints & tools

5. **Mutation budget vs parental** (header `Mut budget`, single) — "Cap on
   mutations from the parental per candidate?"
   - No cap (Recommended unless close-to-parental)
   - ≤ 20
   - (Other = custom integer)

6. **Humanness threshold** (header `Humanness`, single) — "What Humatch score
   should a chain clear to count as human enough?" Ask this only when
   `humanness` is among the objectives.
   - CNN >= 0.8 per chain (Recommended) — the "good" band, the usual working
     value, keeps mutations from the parental low
   - CNN >= 0.9 per chain — "excellent": lower immunogenicity risk, but more
     mutations and more chance of disturbing binding
   - (Other = custom float, or "CNN_P on the pair instead of per chain")

   The bar trades immunogenicity risk against distance from the parental, so it
   belongs to the user, not to us. Humatch alone decides acceptance; Hu-mAb is
   not part of this gate unless the user names it under *Force-use tools*.

7. **Pairwise difference** (header `Pairwise`, single) — "Minimum difference
   required between output candidates (so they aren't near-duplicates)?"
   - At least 1 mutation in VH and in VL (Recommended)
   - No minimum
   - (Other = custom integer VH+VL Hamming floor, e.g. ≥ 3)

8. **Force-use tools** (header `Force use`, multiSelect=true) — "Any tools you
   specifically want USED, beyond the always-on LICHEN + AbLang2 masking?"
   - None — let the workflow decide (Recommended)
   - AntiFold (CDR diversity)
   - p-IgGen (de novo chains)
   - KA-Search (OAS naturalness check)

9. **Exclude tools** (header `Exclude`, multiSelect=true) — "Any tools to
   EXCLUDE from this run?"
   - None (Recommended)
   - LICHEN
   - AbLang2 masking
   - AntiFold

### Interaction mode (fold into whichever call has room)

10. **Phase checkpoints** (header `Checkpoints`, single) — "Should I pause for your
   approval after each phase (validate → humanize → developability → diversify →
   select), or run the whole workflow through and only stop at the end?"
   - Checkpoint after each phase (Recommended)
   - Run unattended — only stop at the end

If the user's opening request already said "just run it" / "don't stop" / similar,
set unattended without asking.

## Recording the answers

Parse the replies into `intake_config` and write to `state.json` before Step 1:

```json
"intake_config": {
  "objectives": ["humanness", "tap", "liabilities"],
  "n_output": 10,
  "diversity_profile": "balanced",
  "split": null,
  "vgene_breadth": "default",
  "vgene_families": null,
  "max_mut_from_parent": null,
  "humanness_threshold": {"metric": "cnn_per_chain", "value": 0.8},
  "min_pairwise_diff": {"vh": 1, "vl": 1},
  "force_tools": [],
  "excluded_tools": [],
  "phase_checkpoints": true
}
```

Field rules:
- `objectives` — list from `humanness` | `tap` | `liabilities` |
  `preserve_binding`, ranked best-first if the user ordered them.
- `n_output` — integer. This is the exact N to return at the end (Step 5).
- `humanness_threshold` — `metric` is `cnn_per_chain` (default) or `cnn_p`;
  `value` is the float a chain must reach. Set only when `humanness` is an
  objective; `ab-opt-humanize` reads it and asks only if it is missing.
- `diversity_profile` — one of `close` | `balanced` | `diverse` | `split`.
- `split` — only set when profile is `split`, e.g.
  `{"n_close": 4, "n_diverse": 6}` summing to `n_output`. Ask for the breakdown
  if the user picked split but didn't give counts.
- `vgene_breadth` — `single` | `standard` | `max`, or explicit families. For a
  lambda parental, swap kv1/kv3 → lv1/lv3 in `vgene_families`.
- `max_mut_from_parent` — integer cap or `null` (no cap). Applied as a filter on
  every candidate's `mutations_from_original`.
- `min_pairwise_diff` — how different any two outputs must be.
  `{"vh": 1, "vl": 1}` (recommended) = at least 1 mutation in VH AND 1 in VL
  between any two outputs (no near-duplicates). An integer = total VH+VL Hamming
  floor. `0` = no minimum.
- `force_tools` / `excluded_tools` — lowercase tool handles
  (`lichen`, `ablang2`, `antifold`, `piggen`, `kasearch`, ...). LICHEN and
  AbLang2 are normally workflow-mandatory diversity tools; if the user excludes
  one, honor it but warn that core framework-diversity coverage will be reduced
  and record the choice in `state.json["decisions"]`.
- `phase_checkpoints` — boolean, default `true`. `true` = pause for user approval
  at every phase boundary (the spine's Phase checkpoint). `false` = run unattended,
  auto-advancing on each exit-gate pass (still post a one-line phase summary).

## Defaults (used for "use defaults" or unanswered questions)

```json
{
  "objectives": ["humanness", "tap", "liabilities"],
  "n_output": 10, "diversity_profile": "balanced", "split": null,
  "vgene_breadth": "standard",
  "vgene_families": {"heavy": ["hv1","hv3","hv4"], "light": ["kv1","kv3"]},
  "max_mut_from_parent": null, "min_pairwise_diff": {"vh": 1, "vl": 1},
  "force_tools": [], "excluded_tools": [], "phase_checkpoints": true
}
```

## How the rest of the workflow consumes this

- **Step 2 (humanize):** drive V-gene `target_gene_H`/`target_gene_L` runs from
  `vgene_families`; honor `vgene_breadth`.
- **Step 4/5 tool selection:** never run a tool in `excluded_tools`; ensure each
  tool in `force_tools` is run at least once.
- **Step 5 diversity gate:** the existing 3-question gate (regions / ranking /
  cross-pair) still applies for the region-level mechanics. CDR editing stays
  governed by that gate (default = framework only, no CDRs) plus Core Principle
  #1. Default the gate's `ranking` from `diversity_profile`
  (`close`→`exploit`, `balanced`→`balanced`, `diverse`/`split`→`explore`) and
  confirm rather than re-interrogating.
- **Step 5 selection / filtering:** return exactly `n_output`; enforce
  `max_mut_from_parent` and `min_pairwise_diff` when selecting the final set;
  shape the close/diverse split from `split`.
- **Every phase boundary:** `phase_checkpoints` drives the spine's Phase
  checkpoint — pause for approve/revise/redo after each phase when `true`,
  auto-advance when `false`.

## Notes

- Do NOT start any tool until `intake_config` is written (or the user said "use
  defaults"). Asking up front is the whole point — a silent default is a skip.
- Keep it to the two AskUserQuestion calls. Don't interrogate beyond what's
  needed; skip any question the user already answered in their opening request.
