---
name: ab-opt-humanize
description: >-
  Humanize antibody framework regions, either on its own or as Step 2 of the
  gated optimization campaign. Use when the user asks to humanize an antibody,
  reduce immunogenicity, raise a CNN_P / humanness score, or generate
  human-germline framework variants. "Humanize this" on its own is this skill
  and nothing else: no campaign intake, no interview about candidate counts or
  diversity -- humanize the chains, report what changed, and offer the rest. Scores humanness with Humatch,
  confirms the acceptance threshold with the user, humanizes the chains that
  fall below it, builds framework diversity across therapeutic V-gene families,
  and writes the accepted variants + gate evidence to
  state.json["gates"]["humanize"]. Hu-mAb is available as an optional second
  opinion on explicit request.
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Step 2 — Humanize

**Before the first tool call in this skill**, load the paths — a session
started in the user's own folder does not otherwise know where AbI lives,
and this is the only line that works for both a cloned repository and a plugin
install:

```bash
. ~/.config/abi/env.sh      # sets $AbI_HOME and $AbI_PYTHON
```

If that file is missing, AbI has not been set up on this machine: say so
and point at `/abi-setup` rather than guessing a path.


Second phase of the gated optimization workflow (spine in `abi_reference.md`).
Framework-only by default — CDRs are preserved (Core Principle #1). Runs after
`ab-opt-validate`, before `ab-opt-developability-fix`.

**Humatch is the humanness tool.** It is the current model and the default for
this phase; it decides, on its own, which chains need humanizing and which
variants are accepted. Hu-mAb is older, OPIG-internal, and **off unless the user
asks for it** — see *Optional: Hu-mAb* at the end.

## Step 0 — fix the two things that are the user's call

Two choices change the result and neither is the tool's to make: how human is
human enough, and which human framework to aim at. Ask both before running
anything — in one `AskUserQuestion` call, not two. Inside a campaign, intake
has already answered them; use what it wrote and say which values you are
using in one line.

### Which V-gene framework

`humatch_humanise` either picks the nearest human V-gene itself or takes an
explicit `target_gene_H` / `target_gene_L`. That choice decides how far the
result travels from the parental, so it is not a default to assume.

> **Question:** "Which human framework should it be humanized onto?" · **header:** `V-gene`
> - *"Default — let Humatch pick the closest match"* (recommended): the fewest framework edits, the nearest thing to the parental
> - *"The therapeutic families — hv1/hv3/hv4, kv1/kv3"*: one humanized variant per family, deliberately further from the parental, for breadth
> - *"A specific gene I will name"*: ask which, and pass it as `target_gene_H` / `target_gene_L`

Default is the right answer for most asks. The families are for someone
building a pool, and they cost both runtime and distance from the parental.
Record the answer in `intake_config["vgene_breadth"]`.

### The acceptance threshold

Humatch returns CNN_H, CNN_L and CNN_P in 0–1. The bands are: <0.5 low,
0.5–0.8 moderate, **>0.8 good**, >0.9 excellent.

Where the bar sits is a judgement, not a property of the tool, because it
trades immunogenicity risk against distance from the parental. **It is the
user's call — suggest, do not assume.**

- `intake_config["humanness_threshold"]` already set → use it, and say which
  value you are using in one line.
- Not set → ask (AskUserQuestion), recommending **≥ 0.8 per chain**, which is
  the "good" band and the usual working value. Offer ≥ 0.9 ("excellent": lower
  immunogenicity risk, more mutations away from parental, more chance of
  disturbing binding) as the stricter alternative. Write the answer to
  `intake_config["humanness_threshold"]` so the rest of the run and the exit
  gate use the same number.

Judge **per chain** (CNN_H and CNN_L each), not on CNN_P alone, unless the user
asks otherwise: a pair whose CNN_P clears the bar can still hide one weak chain.

## Score and humanize

1. **`humatch_classify`** on each chain → CNN_H, CNN_L, CNN_P.
2. **At or above the threshold** → accept that chain; no humanization needed.
3. **Below it** → humanize with **`humatch_humanise`** from the parental, then
   re-score every candidate with `humatch_classify` and keep only those that now
   clear the threshold.
4. **Prefer the candidate closest to the parental** (fewest mutations vs
   parental) among those that clear it.

**Framework diversity — only when Step 0 asked for it.** With
`intake_config["vgene_breadth"]` set to the default, run step 1 and stop:
re-running across families produces a pool nobody asked for.

1. Run `humatch_humanise` with default settings (auto-selected V-gene)
2. Re-run with explicit `target_gene_H`/`target_gene_L` for additional families:
   - Heavy: **hv1, hv3, hv4** (IGHV3 most frequent in therapeutics, then IGHV1, IGHV4; Jayaram et al. 2021 PNAS)
   - Light (kappa): **kv1, kv3** (IGKV1-39, IGKV3-11 are top therapeutic kappa genes)
   - Light (lambda): **lv1, lv3** (if original is lambda)
3. Keep variants that clear the agreed threshold

**The `default` (auto-selected V-gene) humanisation is always the closest to the parental sequence** — it makes the minimum framework edits needed to clear humanness while staying nearest to the input. When the user asks for variants close to the parental, work *harder* from the `default` seed (more diversity passes, more rescue attempts, multiple AbLang2 mask combinations) rather than jumping to hv1/hv3/hv4, which deliberately move further from parental for V-gene exploration. The explicit-target-gene runs are for diversity breadth, not close-to-parental selection.

Do NOT run liabilities or TAP yet — humanization changes the sequence.

**Free / unpaired cysteine note (easy to miss):** `humatch_humanise` can put a
spurious Cys at the FW4 C-terminus. Audit the humanized seed here — each chain
must have exactly 2 cysteines (the C23–C104 disulfide), same as parental — not
only later in diversity outputs.

## Optional: Hu-mAb as a second opinion

Run it **only when the user asks for it by name**, or when they ask for a
humanness result corroborated by a second tool. Never on your own initiative,
and never as a gate the user did not request.

It needs the SAbBox container image and its Random-Forest models, both
OPIG-internal with no public source, so outside OPIG it will simply be
unavailable. Check before promising it:

```bash
cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -c "from claude_agent import execute_check_availability; import json; print(json.dumps(execute_check_availability(), indent=2))"
```

If `run_humab.available` is false, say so in one line and continue with Humatch
alone — this is expected outside OPIG, not a failure to recover from.

When it is available and the user wants it:

- **`run_humab(score_only=True)`** → per-V-gene Random-Forest humanness per
  chain, with `is_human`, `best_vgene`, `best_score` vs its `best_threshold`.
  A chain is human to Hu-mAb when any V-gene clears its threshold.
- **Hu-mAb refines the Humatch output, not the parental.** If it flags a
  *Humatch-humanised* chain, run `run_humab(score_only=False)` on that chain,
  not on the original. The two stay additive (Humatch first, Hu-mAb second)
  instead of producing two divergent humanizations of the parental.
- **Use the Hu-mAb-refined output only if it is better** on Humatch's own score
  while staying acceptably close to parental. Humatch remains the arbiter.
- Light-chain kappa/lambda family from Hu-mAb is advisory only (see the tool
  NOTE) — do not switch kappa↔lambda on Hu-mAb's family call alone.

## Exit gate

Before returning to the spine (Step 3+4 developability-fix), confirm and write to
`state.json["gates"]["humanize"]`:

```json
"humanize": {
  "gate": "humatch_cnn_per_chain",
  "threshold": 0.8,
  "threshold_set_by": "user",
  "humab_used": false,
  "accepted_variants": [{"name": "hv1_kv1", "cnn_h": 0.9x, "cnn_l": 0.9x, "cnn_p": 0.9x, "muts_vs_parental": N}, ...],
  "all_variants_pass_threshold": true,
  "free_cys_audited": true,
  "notes": "V-gene families covered"
}
```

Do NOT advance unless every kept variant clears the agreed threshold on both
chains and the free-Cys audit is clean. At least the `default`
(closest-to-parental) seed plus the requested V-gene breadth should be
represented.

**If Hu-mAb was run at the user's request**, add its result alongside — never in
place of Humatch's, and never as a gate unless the user asked for one:

```json
  "humab_used": true,
  "humab_role": "second opinion, requested by user",
  "humab_agrees": true
```

**Inside a campaign**, hand back to the spine for the **Phase checkpoint** —
present the summary + this gate object and await approval — unless
`intake_config["phase_checkpoints"] == false`.

**Run on its own** — the user asked to humanize and nothing more — this is the
end of the task, not a gate into anything. Report the variants and what
changed, and offer the obvious next steps (developability, diversification, a
full campaign) as an offer. Do not start one.

The checkpoint summary names the threshold that was applied, in one line, so the
acceptance bar is visible rather than buried in the gate object.
