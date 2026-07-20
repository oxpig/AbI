---
name: ab-opt-humanize
description: >-
  Humanize antibody framework regions in Step 2 of the gated optimization
  workflow, after input validation and before developability assessment. Use
  when the user asks to humanize an antibody, reduce immunogenicity, raise a
  CNN_P / humanness score, or generate human-germline framework variants, and
  the chains have already been validated. Assesses humanness with BOTH Humatch
  and Hu-mAb, humanizes chains that fail the agreement gate (humatch_humanise
  plus run_humab), builds framework diversity across therapeutic V-gene
  families, and writes the accepted humanized variants + gate evidence to
  state.json["gates"]["humanize"].
---

# Step 2 — Humanize

Second phase of the gated optimization workflow (spine in `abagent_reference.md`).
Framework-only by default — CDRs are preserved (Core Principle #1). Runs after
`ab-opt-validate`, before `ab-opt-developability-fix`.

**Assess humanness with BOTH tools — this is mandatory for the first humanization step.** Humatch is the priority signal; Hu-mAb is the required complementary second signal.

1. **`humatch_classify` (priority)** → CNN_H, CNN_L, CNN_P (0-1). Thresholds: <0.5 low, 0.5-0.8 moderate, >0.8 good, >0.9 excellent.
2. **`run_humab` (score_only=True)** → per-V-gene Random-Forest humanness for each chain, with `is_human`, `best_vgene`, `best_score` vs its `best_threshold`. Hu-mAb calls a chain human when any V-gene clears its threshold.

**Acceptance gate — BOTH tools must agree the sequence is human. Humatch alone is NOT enough.**
- **Both call it human** → accept (no humanization needed for that chain).
- **They disagree** (one says human, the other not) → the sequence is **not** acceptable. Do **not** pass it on Humatch's score alone — keep humanizing.
- **Both call it non-human** → humanize.
- Light-chain kappa/lambda family from Hu-mAb is advisory only (see the tool NOTE) — do not switch kappa↔lambda on Hu-mAb's family call alone.

**Humanization when a chain fails the gate:**
- Generate humanized candidates with **`humatch_humanise`** (priority) from the parental. This is the first-line humanizer.
- **Hu-mAb refines the Humatch output, not the parental.** If Hu-mAb still flags the *Humatch-humanised* sequence, run **`run_humab(score_only=False)` on that Humatch-humanised chain** — NOT on the original parental. Hu-mAb polishes what Humatch already produced, so the two tools stay additive (Humatch first → Hu-mAb second) rather than producing two divergent independent humanizations of the parental. `humatch_humanise`/`run_humab` both modify framework regions to resemble human germline while preserving CDRs (especially CDR-H3); `vgene_h`/`vgene_l` can target a specific V-gene family (e.g. Hu-mAb's `best_vgene`).
- **Re-score every humanized candidate with BOTH tools** and keep only those both tools now call human.
- **If the Hu-mAb-refined output is better** (clears both tools / more human) → use it.
- **If the Hu-mAb-refined output is not better**, and you need to stay close to parental → move on to the **next candidate that is closest to the parental** (fewest mutations vs parental) among those that pass both tools.

**Framework diversity — use multiple therapeutic V-gene families:**
1. Run `humatch_humanise` with default settings (auto-selected V-gene)
2. Re-run with explicit `target_gene_H`/`target_gene_L` for additional families:
   - Heavy: **hv1, hv3, hv4** (IGHV3 most frequent in therapeutics, then IGHV1, IGHV4; Jayaram et al. 2021 PNAS)
   - Light (kappa): **kv1, kv3** (IGKV1-39, IGKV3-11 are top therapeutic kappa genes)
   - Light (lambda): **lv1, lv3** (if original is lambda)
3. Keep variants with CNN_P > 0.8

**The `default` (auto-selected V-gene) humanisation is always the closest to the parental sequence** — it makes the minimum framework edits needed to clear humanness while staying nearest to the input. When the user asks for variants close to the parental, work *harder* from the `default` seed (more diversity passes, more rescue attempts, multiple AbLang2 mask combinations) rather than jumping to hv1/hv3/hv4, which deliberately move further from parental for V-gene exploration. The explicit-target-gene runs are for diversity breadth, not close-to-parental selection.

Do NOT run liabilities or TAP yet — humanization changes the sequence.

**Free / unpaired cysteine note (easy to miss):** `humatch_humanise` can put a
spurious Cys at the FW4 C-terminus. Audit the humanized seed here — each chain
must have exactly 2 cysteines (the C23–C104 disulfide), same as parental — not
only later in diversity outputs.

## Exit gate

Before returning to the spine (Step 3+4 developability-fix), confirm and write to
`state.json["gates"]["humanize"]`:

```json
"humanize": {
  "assessed_both_tools": true,
  "accepted_variants": [{"name": "hv1_kv1", "cnn_p": 0.9x, "humab_human_H": true, "humab_human_L": true, "muts_vs_parental": N}, ...],
  "all_variants_pass_both_tools": true,
  "free_cys_audited": true,
  "notes": "V-gene families covered; whether Hu-mAb humanized output was used"
}
```

Do NOT advance unless every kept variant passes BOTH Humatch and Hu-mAb, and the
free-Cys audit is clean. At least the `default` (closest-to-parental) seed plus
the requested V-gene breadth should be represented.

Then hand back to the spine for the **Phase checkpoint** — present the summary +
this gate object to the user and await approval — unless
`intake_config["phase_checkpoints"] == false`.
