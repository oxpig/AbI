---
name: ab-opt-developability-fix
description: >-
  Assess and fix antibody developability, either on its own or as Steps 3-4 of
  the gated optimization campaign. Use when the user asks to fix TAP flags,
  reduce sequence liabilities (deamidation, oxidation, glycosylation,
  isomerization), remove charge/hydrophobic patches, or improve developability.
  Asked on its own -- "check its developability", "why is PNC amber" -- it is
  this skill alone: no campaign intake and no interview. Runs run_tap + check_liabilities on each
  variant, then applies directed liability fixes (rule-based and model-based
  paths), framework-compensatory TAP fixes, and CDR fixes as a last resort — one
  fix at a time, re-scoring after each. Includes the TAP-metric and liability
  reference tables. Writes fixed variants + gate evidence to
  state.json["gates"]["developability_fix"].
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Steps 3-4 — Assess developability & fix issues

Third phase of the gated optimization workflow (spine in `abi_reference.md`).
Runs after `ab-opt-humanize`, before `ab-opt-diversify`. Governed by Core
Principles #1 (CDR Conservation), #2 (One Fix at a Time), #4 (Generated Residues
Are Not Final), and #5 (No Universal Fix).

## Step 3 — Assess

Run `run_tap` and `check_liabilities` on each humanized variant. Then proceed to
the fixes below.

## Step 4 — Fix issues

**Priority order:** Directed liability fixes → Framework compensation for TAP → CDR fixes (last resort)

### 4a. Directed Liability Fixes (first — fast, safe)

**You do not have to fix every detected liability.** `check_liabilities` is a motif scanner — it flags every match. Some matches are unfixable in practice (canonical fold residues — see the fold-criticality filter below), some are low-impact (e.g., a buried Met where oxidation risk is minimal), and some are CDR-locked by the user's Step-5 choice. Decide *per liability* whether to attempt a fix. Liabilities that you choose not to fix should be acknowledged in the run log with the reason; they are not silently discarded and they do not block the workflow.

For each liability you decide to fix, generate candidate fixes from **two parallel paths** — both run, both saved. Do NOT pick a single fix up front; the user can compare the rule-based and model-based fixes side by side from the final table.

**Path 1 — Rule-based (`suggest_liability_fixes`):**
- Returns alternative fixes per motif. The list order is NOT a preference ranking — treat the entries as equal candidates.
- Apply each candidate with `mutate_sequence` (one variant per fix).

**Path 2 — Model-based (`ablang2_score` mask):**
- Mask **one position at a time** in `ablang2_score` (paired VH/VL — same call used for FW diversity in Step 5). For multi-position motifs (`DG`, `NS`/`NT`/`NG`, `N-X-S/T`), iterate single-position masks across each position of the motif; do NOT mask the whole motif jointly.
- Read `residue_likelihoods[chain][i].top_predictions` (top-5 amino acids per masked position with scores).
- Build candidates by substituting top-K predictions. Drop any that (a) re-create the same motif, or (b) introduce another known liability. **Keep** candidates that revert toward the parental (pre-humanisation) residue — these are legitimate fixes.
- Apply each surviving candidate with `mutate_sequence`.

**Fold-criticality filter (always applies to BOTH paths, regardless of region):** skip the liable position entirely if it is one of: VH/VL **C23**, **C104** (disulfide), VH **W41/W36/W118**, VL **W41/W35** (canonical fold Trps). These positions hold the immunoglobulin fold; their "liability" is a false positive of motif detection and substituting them destroys binding. `suggest_liability_fixes` will still list them as low-risk Framework — override that.

**AbLang2 caveat for liability positions:** the model is trained on natural antibody sequences that include liability-bearing germlines. At a typical Met / Asn / Asp position, `top_predictions[0]` is often the liable residue itself (e.g., M at a Met position) because that is the most natural AA given context. This is expected behaviour — clause (a) filters it out — not a setup error.

**Both paths feed the same scoring step:**
1. **Paratope guard for CDR fixes:** if the liability position is in a CDR, you MUST run `predict_structure` → `run_paragraph` before applying any fix. Do NOT apply if the position is a paratope residue. This is not optional.
2. **Verify the liability is actually gone:** run `check_liabilities` on every post-mutation variant and confirm `total_liabilities` decreased and the specific motif is no longer in `motifs_found`. A candidate that picked a top-K replacement which inadvertently kept the motif (or created a new one) must be discarded here, not after scoring.
3. Score every surviving variant with `humatch_classify`.
4. Keep variants that do not degrade humanness vs the parent. The AbLang2 likelihood from the same call (Path 2) provides an additional ranking signal; for Path 1 variants you may run `ablang2_score` (no mask) to get the same likelihood.
5. **Save both paths' variants in the final candidate table when they differ** — do not silently pick a single winner. Tag each row with its path (`liability_fix_path1`, `liability_fix_path2`) and the specific mutation, so the user can compare side by side. When Path 1 and Path 2 produce the same mutation (common for canonical single-position motifs like Met-ox), one row is fine — tag it `liability_fix_path1+path2`.
6. Variants that survive feed forward to TAP / downstream — they are refinements of the parent, not new diversity (do not count toward Step 5 diversity targets).

### 4b. TAP Flag Remediation

**Diagnose first** — identify what drives the flag:
- **SFvCSP:** Compare Net Heavy vs Light Fv Charge → identify extreme chain. Check `Linear_Charge_xCDR` vs total Fv charge to determine if CDR-driven or FW-driven.
- **PSH:** Check `Patch_Hydrophob_CDR` — look for W/F/Y/L/I/V clusters per CDR.
- **PPC/PNC:** Check `Patch_Pos/Neg_Charge_CDR` — find K/R/H or D/E clusters per CDR.

**Fix priority for charge flags:**
1. **Compensatory FW changes first** — add opposite charge in framework to balance. Use `mutate_sequence`/AntiFold/AbLang/AbLang2 on FW regions only.
2. **CDR fixes second** — only if FW compensation is insufficient AND TAP diagnostics confirm the CDR is the source. Follow CDR Conservation rules (Core Principle #1).

**Diversify the fix — do NOT apply one monolithic charge fix to the whole set (MANDATORY).** A TAP flag almost always has several independent solutions; find and use at least **2–3 mechanistically different** ones rather than stamping the same mutation pair onto every output. This is a specific instance of **Core Principle #5 (No Universal Fix)** — see the reference. The moment one specific mutation is on its way to appearing in *every* final, STOP and apply the prove-it/distribute-it/log-it procedure from Core Principle #5, whether the edit is a charge fix, a humanness (CNN_P/CNN_H/CNN_L) fix, or a liability fix.

- **Choose fix positions by STRUCTURAL ROLE, not just sequence region.** Before committing a charge mutation, check the position's role on the structure (interface / CDR-supporting / solvent — the same per-structure side-chain-contact test as the binding-risk screen, checking BOTH the WT and mutant side chain, closer wins). Prefer `none`/solvent positions; avoid interface and CDR-supporting (Vernier) positions — a residue can be "framework" by IMGT yet pack against a CDR loop or the VH–VL interface (e.g. IMGT 80 is commonly CDR-supporting). Log the role of every charge-fix position chosen.

**Every diagnosed flag needs a fix plan.** After diagnosing a TAP flag, log your fix strategy — e.g., "SFvCSP driven by VL negative charge. Plan: (1) try compensatory FW mutations here in Step 4, (2) if insufficient, use LICHEN in Step 5 to generate charge-balanced VLs." Both Step 4 fixes and Step 5 diversity tools are valid approaches, but you must name the problem, choose the approach deliberately, and verify after Step 5 that the problem was actually resolved. Do not move past a diagnosed flag without a plan.

**Wrong framework check:** If TAP flags persist, check if Humatch picked the wrong chain type or V-family. Re-run Humatch with a different `target_gene`.

**Kappa vs Lambda — use LICHEN first, not Humatch:**
Not all light chain CDRs fit in both kappa and lambda frameworks. LICHEN is naturally kappa-biased (92% of marketed therapeutics use kappa).
- To test: run `run_lichen` with the heavy chain + original light CDRs (via `cdrs` param). If LICHEN returns lambda despite its kappa bias, those CDRs likely need lambda — do not force kappa via Humatch.
- Only consider switching lambda→kappa when the humanized light is lambda AND has unresolvable TAP issues caused by the lambda framework (not the CDRs themselves).

### 4c. AntiFold Usage

AntiFold is a **screening tool**, not an optimizer. It does NOT optimize for charge or hydrophobicity.
**Training bias:** Trained on SAbDab (41% mouse structures) — proposes non-human FW residues that undo humanization.
**Use on CDR regions ONLY** — do NOT use on framework regions. For framework diversity, use Humatch with different `target_gene` values or AbLang masking instead.
1. **Target only CDR regions driving the problem** — only when that CDR is confirmed as the TAP flag source and framework compensation was insufficient.
2. **Generate** variants (10-20)
3. **Pre-screen** with inline Python: count charged residues, check motifs, compare to original
4. **Select** only variants showing improvement in the target property
5. **Validate** selected variants with `humatch_classify` + `run_tap`

### 4d. General Fix Rules
- Apply one fix at a time, re-score after each (Core Principle #2)
- After any fix, re-check humanness wasn't degraded
- **Diversify TAP fixes across the output set (MANDATORY).** If a flag ends up fixed the same way on every candidate, generate at least 2–3 alternative fixes (different chemistry / positions) and distribute them — a single shared fix is a single point of failure (Core Principle #5, and see 4b).
- **If a kept candidate carries a critical (interface) or moderate (CDR-supporting) risk mutation — TAP-fix mutations included — you MUST generate and include at least one alternative-solution variant** (re-roll at a solvent position / revert / different fix mechanism), score it (TAP + CNN), and keep it alongside. Core Principle #4.
- Stop when: all TAP green and liabilities acceptable, OR no improvement after 2 consecutive attempts

## TAP Metrics Reference

Five metrics compared against clinical-stage therapeutics (Raybould et al., PNAS 2019):

| Metric | What it measures | Risk |
|--------|-----------------|------|
| **L** | Total CDR Length (safe: 40-70 residues) | Unusual CDR lengths |
| **PSH** | Patches of Surface Hydrophobicity | Aggregation |
| **PPC** | Patches of Positive Charge | Solubility |
| **PNC** | Patches of Negative Charge | Solubility |
| **SFvCSP** | Structural Fv Charge Symmetry | Stability |

Flags: green = normal, amber = at extremes (potential risk), red = outside clinical range.

## Liabilities Reference

| Liability | Pattern | Safe Fix |
|-----------|---------|----------|
| N-linked glycosylation | NxS/T (x!=P) | N→Q |
| Met oxidation | M (CDRs/Verniers) | M→L |
| Trp oxidation | W (CDRs/Verniers) | W→Y or W→F |
| Asn deamidation | NG/NS/NT (CDRs/Verniers) | N→Q or G/S/T→A |
| Asp isomerization | DG/DS/DT/DD/DH (CDRs/Verniers) | D→E or G/S/T→A |
| Lysine glycation | KE/KD/EK/ED (CDRs/Verniers) | Context-dependent |
| Integrin binding | RGD/RYD/LDV | Break motif (G→A, D→E) |
| CD11c/CD18 binding | GPR | P→A |
| Fragmentation | DP (CDRs/Verniers) | D→E |

Count: 0 = ideal, 1-3 = acceptable, 4+ = consider optimization.

## Exit gate

Before returning to the spine (Step 5 diversify), confirm and write to
`state.json["gates"]["developability_fix"]`:

```json
"developability_fix": {
  "assessed": {"tap": true, "liabilities": true},
  "liabilities_addressed": true,
  "liabilities_before_after": {"<variant>": {"before": N, "after": M}},
  "unfixed_liabilities_logged": [{"variant": "...", "motif": "...", "reason": "..."}],
  "tap_flags_have_fix_plan": true,
  "no_universal_fix": true,
  "notes": "which flags were fixed and by what mechanism; CP#5 search evidence if any fix is shared"
}
```

Do NOT advance unless: liability fixes were attempted (or each un-fixed liability
is logged with a reason — `liabilities_before_after` shows the decreases), every
diagnosed TAP flag has a fix plan, and any fix landing on >1 candidate has ≥2
mechanistically distinct alternatives per Core Principle #5. These two conditions
— liabilities actually reduced, and no single fix made universal without a logged
search — are the behaviors this phase most often skips; the gate exists to catch
exactly them.

Then hand back to the spine for the **Phase checkpoint** — present the summary +
this gate object to the user and await approval — unless
`intake_config["phase_checkpoints"] == false`.
