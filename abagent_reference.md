# ABagent Quick Reference

## Environment Setup

**Project directory:** `/scratch/fast/ziv/ABagent/`
Installed: Humatch, ANARCI, ImmuneBuilder, AntiFold, AbLang, AbLang2, LICHEN, p-IgGen, SPACE2, Paragraph, SCALOP, KA-Search, pandas, numpy.
TAP runs via singularity at `/opig-shared/datasets/SAbBox/singularity/sabbox.sif`.

## Output Directory — DO THIS FIRST

```bash
RUN_DIR=/scratch/fast/ziv/ABagent/outputs/claude_code/<case_name>_$(date +%Y-%m-%d_%H%M)
mkdir -p $RUN_DIR && cd $RUN_DIR
```
All tool outputs land here. Tell the user the path at the start.

## How to Call Tools

All tools are Python functions in `claude_agent.py`. From the run dir:
```bash
cd $RUN_DIR && PYTHONPATH=/scratch/fast/ziv/ABagent python -c "from claude_agent import ..."
```
**Tools can take time on CPUs** (TAP, AntiFold, ImmuneBuilder ~1-10 min). Do not set aggressive timeouts.

## Tool Signatures

```python
execute_anarci_number(sequence: str, chain_name: str = "Chain") -> dict  # CPU | 0 MB GPU | ~0.4s
# Returns: is_antibody, chain_type (H/K/L/A/B), species, cdrs, germlines, sequence_quality

execute_humatch_classify(heavy=None, light=None, csv_file=None, heavy_col="heavy", light_col="light", name_col=None) -> dict  # GPU | ~700 MB | ~8s
# Single mode: heavy + light -> cnn_h, cnn_l, cnn_p
# Batch mode: csv_file -> output CSV with scores

execute_humatch_humanise(heavy=None, light=None, csv_file=None, heavy_col="heavy", light_col="light", output_file=None) -> dict  # GPU | ~1.7 GB | ~25s typical, up to several min on heavily-mouse inputs (CNN_H < 0.2)
# Single: -> humanized_heavy, humanized_light, cnn_h, cnn_l, cnn_p, edits
# Batch: csv_file -> output CSV

execute_run_humab(heavy=None, light=None, name="humab", score_only=True, vgene_h=None, vgene_l=None, threshold_h=None, threshold_l=None) -> dict  # runs in sabbox.sif (like TAP) | score ~15s | humanise: minutes (RF-based, scales with #mutations needed; slower without a free GPU)
# Hu-mAb (Marks et al. 2021): per-V-gene Random-Forest humanness scoring + humanisation. Runs INSIDE the SAbBox container (same image as TAP); the RF models are bind-mounted from sabbox_local/data/humab_models — no venv install.
# score_only=True (DEFAULT — the humanness CHECK): per chain -> {is_human, best_vgene, best_score, best_threshold, best_margin, scores:{vgene:{score,threshold,human,margin}}}. A chain is "human" to Hu-mAb if ANY V-gene score >= that V-gene's threshold. Heavy or light alone is allowed.
# score_only=False (humanisation): iterative residue substitution -> humanised_heavy, humanised_light, mutations_h, mutations_l. vgene_h/vgene_l force a target V-gene RF model; threshold_h/threshold_l override the humanised-score thresholds. CDR-preserving (framework mutations only), like humatch_humanise.
# NOTE: Hu-mAb's built-in kappa/lambda classifier can mislabel kappa light chains as lambda in score mode — treat the light-chain V-gene *family* as advisory. Humatch remains the humanness priority; Hu-mAb is the complementary second signal.

execute_predict_structure(heavy=None, light=None, output_name=None, antibodies=None) -> dict  # GPU | ~2.9 GB | ~14s
# Single: heavy + light -> pdb_file
# Batch: antibodies=[{name, heavy, light}, ...] -> output_dir with PDBs
# Returns mean_bfactor: mean per-residue RMSPE (Å). Lower = confident. Per-residue >1 Å = likely inaccurate.

execute_run_tap(heavy=None, light=None, ncores=None, antibodies=None) -> dict  # GPU | ~3 GB | ~35s single, ~4s/ab amortized in batch (n=10, ncores=16)
# Single: heavy + light -> tap_results keyed by "Fv1"
# Batch: antibodies=[{name, heavy, light}, ...] -> tap_results keyed by name
# Container runs with --nv; ABodyBuilder2 structure prediction uses GPU, rest is CPU.
# Returns: tap_results with Flags (L, PSH, PPC, PNC, SFvCSP), charge data
# ncores: defaults to min(cpu_count, 4). In batch mode, ncores parallelizes across antibodies — raise it.

execute_run_antifold(pdb_file: str, num_sequences=10, temperature=0.2, regions="CDR1 CDR2 CDR3") -> dict  # GPU | ~1.5 GB | ~12s
# Returns: fasta_file, sequences[{header, sequence}] (VH/VL separated by /)
# Regions: CDR1 CDR2 CDR3 | CDRH1-3 | CDRL1-3 | FW1-4 | FWH1-4 | FWL1-4 | all allH allL
# Temperature: 0.10-0.15=conservative, 0.20=default, 0.25-0.30=moderate, >0.30=caution

execute_check_liabilities(sequence: str, chain_name: str = "Chain") -> dict  # CPU | 0 MB GPU | ~0s
# Returns: total_liabilities, liabilities[{liability, count, motifs_found[{motif, imgt_positions}], risk}]

execute_suggest_liability_fixes(sequence: str, chain_name: str = "Chain") -> dict  # CPU | 0 MB GPU | ~0s
# Returns: suggestions[{liability, motif, imgt_positions, region, suggested_fixes[{mutation, risk}]}]

execute_mutate_sequence(sequence: str, mutations: str, chain_name: str = "Chain") -> dict  # CPU | 0 MB GPU | ~0s
# mutations format: "D30N, E95Q" (orig_aa + IMGT_pos + new_aa)

execute_ablang_restore(sequence: str, chain_type: str = "heavy", mask_positions: list = None) -> dict  # CPU | 0 MB GPU | ~135s
# AbLang v1: single-chain, germline-focused. Best for restoring missing/truncated residues.
# Mark missing with '*' or provide mask_positions (1-indexed).

execute_ablang2_score(heavy: str, light: str, mask_positions_heavy=None, mask_positions_light=None) -> dict  # GPU | ~3.5 GB | ~5s
# AbLang2: paired VH/VL, NGL-focused. Better for scoring mutations away from germline.

execute_run_lichen(heavy: str, n=10, germline_seed=None, filtering=None, custom_seed=None, cdrs=None) -> dict  # GPU | ~1.2 GB | per-call (n=10): ~15s unconstrained, ~70s with cdrs, ~3.5min with filtering=['Humatch']
# Generate light chains for a heavy chain.
# germline_seed: e.g. ["IGKV1"] to constrain V-gene family
# filtering: ["redundancy", "diversity", "ANARCII", "Humatch", "AbLang2"]
# cdrs: [CDRL1, CDRL2, CDRL3] — use None for positions to generate freely
# cdrs= and filtering= scale per call — e.g. 18 sequential calls with cdrs= ≈ 21 min. This is expected cost; plan timeouts/parallelism. LICHEN is mandatory in Step 5 — do NOT skip it because it looks slow.
# RUN SEQUENTIALLY: never spawn parallel LICHEN operators. Chain calls one after the other (one operator looping internally, or serial operators), regardless of free VRAM.
#
# *** CRITICAL — a LICHEN light is SPECIFIC to its input heavy ***
# LICHEN co-optimizes the light for the GIVEN heavy. Reusing lights generated for one heavy (e.g. the parental) on
# OTHER heavies is cross-pairing and violates cross_pair=false. So to diversify both chains, call LICHEN per heavy and
# keep each light with the heavy it was generated for. LICHEN is slow, so do this only for a representative subset of
# the best / most-diverse heavies, and use ablang2 masking to diversify the lights for the rest.

execute_run_piggen(heavy=None, light=None, n=10, temperature=1.2, developable=False) -> dict  # GPU | ~630 MB | ~14s
# Modes: heavy only → generate light; light only → generate heavy; neither → de novo; both → score
# developable=True uses developability-optimized model

execute_run_space2(pdb_files: list, cutoff=1.25, n_jobs=-1) -> dict  # CPU | 0 MB GPU | varies
# Cluster antibodies by structural CDR similarity. Requires ≥2 IMGT-numbered PDBs (chain IDs H/L).

execute_run_paragraph(pdb_file: str, heavy_chain="H", light_chain="L") -> dict  # CPU | ~26 MB GPU | ~0.6s
# Predict paratope from structure. Returns binding_residues (probability ≥ 0.734).

execute_run_itsflexible(pdb_file: str, chain="H", resi_start=107, resi_end=116, predictor="loop", ab_chains=None) -> dict  # CPU | 0 MB GPU | ~1-2s
# Classify CDR / loop conformational flexibility from a PDB. Returns flexibility_score 0-1 (higher = more flexible, multi-conformer).
# predictor="loop": similarity over loop residues (default CDR3 bounds 107-116). "anchors": over flanking Fv residues (use 105-118).
# Requires IMGT-numbered PDB. Pass ab_chains (e.g. "HL") for antibodies; defaults to `chain`.

execute_run_scalop(sequence: str) -> dict  # CPU | 0 MB GPU | ~0.6s
# Assign canonical forms to CDR loops. Accepts VH or VL or VH/VL joined by '/'.

execute_run_kasearch(sequences: list, chain="Heavy", species="Any", regions=["whole"], length_matched=[False], keep_best_n=10, database="/opig-shared/datasets/kasearch/oasdb_tiny_20230111", local_oas_path="/opig-shared/datasets/oas/unpaired/") -> dict  # CPU | 0 MB GPU | varies
# Search OAS for similar antibodies. regions: ["whole"], ["cdrs"], ["cdr3"]
# Defaults use shared OPIG mirrors — fully offline, no HTTP 404s. For wider search, swap database to oasdb_small_20230111 (~86M seqs) or oasdb_20230111 (~2.4B seqs, paper version).
```

---

## Core Principles

These rules override all other guidance. Follow them in every optimization.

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

---

## Gated Optimization Workflow

Each step gates the next — do NOT skip ahead.

### Step 0: Intake (do this FIRST)

Before Step 1, run the **`ab-optimization-intake`** skill to collect the user's
campaign-level requirements (objective, output count, diversity profile, V-gene
breadth, mutation budget vs parental, minimum pairwise difference, force/exclude
tools) via the AskUserQuestion tool. It writes `state.json["intake_config"]`.
Skip only what the user already stated, or entirely if the user says "use
defaults". Do NOT start any tool until `intake_config` is recorded.

### Step 1: Validate Input

Run `anarci_number` on both chains.
- **STOP** if `is_antibody=false` — tell user: "Not a valid antibody variable domain"
- **STOP** if chain_type is A or B — it's a TCR, antibody tools cannot be used
- If `sequence_quality="INCOMPLETE"` — use `ablang_restore` to fill missing residues, then re-validate
- If both chains are the same type, flag the mismatch
- Note chain types (H, K, L) and species
- If only heavy chain provided, generate light chains with `run_lichen`, if only light chain provided, generate heavy chains with `run_piggen`

### Step 2: Humanize

**Assess humanness with BOTH tools — this is mandatory for the first humanization step.** Humatch is the priority signal; Hu-mAb is the required complementary second signal.

1. **`humatch_classify` (priority)** → CNN_H, CNN_L, CNN_P (0-1). Thresholds: <0.5 low, 0.5-0.8 moderate, >0.8 good, >0.9 excellent.
2. **`run_humab` (score_only=True)** → per-V-gene Random-Forest humanness for each chain, with `is_human`, `best_vgene`, `best_score` vs its `best_threshold`. Hu-mAb calls a chain human when any V-gene clears its threshold.

**Acceptance gate — BOTH tools must agree the sequence is human. Humatch alone is NOT enough.**
- **Both call it human** → accept (no humanization needed for that chain).
- **They disagree** (one says human, the other not) → the sequence is **not** acceptable. Do **not** pass it on Humatch's score alone — keep humanizing.
- **Both call it non-human** → humanize.
- Light-chain kappa/lambda family from Hu-mAb is advisory only (see the tool NOTE) — do not switch kappa↔lambda on Hu-mAb's family call alone.

**Humanization when a chain fails the gate:**
- Generate humanized candidates with **`humatch_humanise`** (priority). When Hu-mAb flagged the chain, **also** run **`run_humab(score_only=False)`** to get Hu-mAb's own humanized output. `humatch_humanise`/`run_humab` both modify framework regions to resemble human germline while preserving CDRs (especially CDR-H3); `vgene_h`/`vgene_l` can target a specific V-gene family (e.g. Hu-mAb's `best_vgene`).
- **Re-score every humanized candidate with BOTH tools** and keep only those both tools now call human.
- **If Hu-mAb's humanized output is better** (clears both tools / more human) → use it.
- **If Hu-mAb's humanized output is not better**, and you need to stay close to parental → move on to the **next candidate that is closest to the parental** (fewest mutations vs parental) among those that pass both tools.

**Framework diversity — use multiple therapeutic V-gene families:**
1. Run `humatch_humanise` with default settings (auto-selected V-gene)
2. Re-run with explicit `target_gene_H`/`target_gene_L` for additional families:
   - Heavy: **hv1, hv3, hv4** (IGHV3 most frequent in therapeutics, then IGHV1, IGHV4; Jayaram et al. 2021 PNAS)
   - Light (kappa): **kv1, kv3** (IGKV1-39, IGKV3-11 are top therapeutic kappa genes)
   - Light (lambda): **lv1, lv3** (if original is lambda)
3. Keep variants with CNN_P > 0.8

**The `default` (auto-selected V-gene) humanisation is always the closest to the parental sequence** — it makes the minimum framework edits needed to clear humanness while staying nearest to the input. When the user asks for variants close to the parental, work *harder* from the `default` seed (more diversity passes, more rescue attempts, multiple AbLang2 mask combinations) rather than jumping to hv1/hv3/hv4, which deliberately move further from parental for V-gene exploration. The explicit-target-gene runs are for diversity breadth, not close-to-parental selection.

Do NOT run liabilities or TAP yet — humanization changes the sequence.

### Step 3: Assess Developability

Run `run_tap` and `check_liabilities` on each humanized variant. Then proceed to Step 4 to fix issues.

### Step 4: Fix Issues

**Priority order:** Directed liability fixes → Framework compensation for TAP → CDR fixes (last resort)

#### 4a. Directed Liability Fixes (first — fast, safe)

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

#### 4b. TAP Flag Remediation

**Diagnose first** — identify what drives the flag:
- **SFvCSP:** Compare Net Heavy vs Light Fv Charge → identify extreme chain. Check `Linear_Charge_xCDR` vs total Fv charge to determine if CDR-driven or FW-driven.
- **PSH:** Check `Patch_Hydrophob_CDR` — look for W/F/Y/L/I/V clusters per CDR.
- **PPC/PNC:** Check `Patch_Pos/Neg_Charge_CDR` — find K/R/H or D/E clusters per CDR.

**Fix priority for charge flags:**
1. **Compensatory FW changes first** — add opposite charge in framework to balance. Use `mutate_sequence`/AntiFold/AbLang/AbLang2 on FW regions only.
2. **CDR fixes second** — only if FW compensation is insufficient AND TAP diagnostics confirm the CDR is the source. Follow CDR Conservation rules (Core Principle #1).

**Diversify the fix — do NOT apply one monolithic charge fix to the whole set (MANDATORY).** A TAP flag almost always has several independent solutions; find and use at least **2–3 mechanistically different** ones rather than stamping the same mutation pair onto every output.

**This rule is NOT limited to TAP/charge fixes — it applies to ANY mutation that would otherwise become universal across the output set, including a humanness (CNN_P / CNN_H / CNN_L) fix, a liability fix, or any single edit you are tempted to make a mandatory "base" carried by every candidate.** The moment one specific mutation is on its way to appearing in *every* final, STOP and treat it as a monolithic fix:
1. **Prove it is necessary before making it universal.** Generate a small probe pool that does NOT contain the candidate edit and score the relevant goal (e.g. for a CNN_P fix: take the seed *without* the edit, apply 1–3 *other* framework edits, run `humatch_classify`, and see whether any combination also clears the threshold). A single humatch-/humanise-endorsed edit is a *candidate*, not a mandate (Core Principle #4) — the tool that proposed it does not own that position.
2. **If alternatives exist, distribute them.** Build a subset of finals that meet the goal via a *different* mechanism, so the set does not uniformly depend on one residue. The user should see genuinely different solutions at that position, not N copies of one.
3. **If — and only if — a genuine search finds no alternative**, you may carry the edit on all candidates, but you MUST log the search you ran (what you tried, what scores it produced) and state explicitly that the universal edit is *proven necessary*, not assumed. An unsearched universal edit is a workflow violation even when it is individually safe and effective.
- **Choose fix positions by STRUCTURAL ROLE, not just sequence region.** Before committing a charge mutation, check the position's role on the structure (interface / CDR-supporting / solvent — the same per-structure side-chain-contact test as the binding-risk screen, checking BOTH the WT and mutant side chain, closer wins). Prefer `none`/solvent positions; avoid interface and CDR-supporting (Vernier) positions — a residue can be "framework" by IMGT yet pack against a CDR loop or the VH–VL interface (e.g. IMGT 80 is commonly CDR-supporting). Log the role of every charge-fix position chosen.

**Every diagnosed flag needs a fix plan.** After diagnosing a TAP flag, log your fix strategy — e.g., "SFvCSP driven by VL negative charge. Plan: (1) try compensatory FW mutations here in Step 4, (2) if insufficient, use LICHEN in Step 5 to generate charge-balanced VLs." Both Step 4 fixes and Step 5 diversity tools are valid approaches, but you must name the problem, choose the approach deliberately, and verify after Step 5 that the problem was actually resolved. Do not move past a diagnosed flag without a plan.

**Wrong framework check:** If TAP flags persist, check if Humatch picked the wrong chain type or V-family. Re-run Humatch with a different `target_gene`.

**Kappa vs Lambda — use LICHEN first, not Humatch:**
Not all light chain CDRs fit in both kappa and lambda frameworks. LICHEN is naturally kappa-biased (92% of marketed therapeutics use kappa).
- To test: run `run_lichen` with the heavy chain + original light CDRs (via `cdrs` param). If LICHEN returns lambda despite its kappa bias, those CDRs likely need lambda — do not force kappa via Humatch.
- Only consider switching lambda→kappa when the humanized light is lambda AND has unresolvable TAP issues caused by the lambda framework (not the CDRs themselves).

#### 4c. AntiFold Usage

AntiFold is a **screening tool**, not an optimizer. It does NOT optimize for charge or hydrophobicity.
**Training bias:** Trained on SAbDab (41% mouse structures) — proposes non-human FW residues that undo humanization.
**Use on CDR regions ONLY** — do NOT use on framework regions. For framework diversity, use Humatch with different `target_gene` values or AbLang masking instead.
1. **Target only CDR regions driving the problem** — only when that CDR is confirmed as the TAP flag source and framework compensation was insufficient.
2. **Generate** variants (10-20)
3. **Pre-screen** with inline Python: count charged residues, check motifs, compare to original
4. **Select** only variants showing improvement in the target property
5. **Validate** selected variants with `humatch_classify` + `run_tap`

#### 4d. General Fix Rules
- Apply one fix at a time, re-score after each
- After any fix, re-check humanness wasn't degraded
- **Diversify TAP fixes across the output set (MANDATORY).** If a flag ends up fixed the same way on every candidate, generate at least 2–3 alternative fixes (different chemistry / positions) and distribute them — a single shared fix is a single point of failure (see 4b).
- **If a kept candidate carries a critical (interface) or moderate (CDR-supporting) risk mutation — TAP-fix mutations included — you MUST generate and include at least one alternative-solution variant** (re-roll at a solvent position / revert / different fix mechanism), score it (TAP + CNN), and keep it alongside. Core Principle #4.
- Stop when: all TAP green and liabilities acceptable, OR no improvement after 2 consecutive attempts

### Step 5: Diversify & Select

#### MANDATORY FIRST ACTION — ask the user three questions (one prompt):

**This is a HARD GATE. You MUST ask the user before running ANY diversity tool (LICHEN, ablang2 masking, AntiFold, p-IgGen, humatch_humanise). Do NOT assume defaults. Do NOT write "Setting diversity config to defaults and moving to Step 5" — that is a skip and is not acceptable. Wait for the user's reply, parse it into `diversity_config`, then proceed.**

Ask exactly this (one message, three questions):

1. **Which regions may I mutate?** (default: all framework, no CDRs. Examples: `FW1-4`, `all FW + CDR1`, `FWH1 FWH3 CDRL2`, `all`)
2. **Ranking preference?** `exploit` (tight score threshold, few variants — current behavior) / `balanced` (default — wider pool, standard threshold) / `explore` (looser threshold, wider ablang2 top-k per masked position, enforce minimum pairwise Hamming distance between kept sequences)
3. **Cross-pair VH × VL combinations?** (default: no — keep pairs as generated)

If the user replies *"use defaults"* or similar, apply the documented defaults. Otherwise parse their answer. Only then write `diversity_config` to `state.json` and proceed.

Parse answers into a canonical `diversity_config` and write to `state.json` before running any diversity tool:

```json
"diversity_config": {
  "allowed_regions": ["FWH1","FWH2","FWH3","FWH4","FWL1","FWL2","FWL3","FWL4"],
  "ranking": "balanced",
  "cross_pair": false
}
```

Validation:
- Reject unknown region tokens — re-prompt the user.
- Warn if CDR-H3 is included (highest binding risk).
- If blank: apply defaults (all FW, balanced, no cross-pair).

Every diversity tool must respect `allowed_regions`:
- `ablang2_score` masking — mask only IMGT positions inside `allowed_regions`
- `run_antifold` — pass `regions=` derived from `allowed_regions` (do NOT use the tool's CDR-only default)
- Liability fixes — reject any fix whose position sits outside `allowed_regions`
- LICHEN / `humatch_humanise` — unaffected (framework-focused); skip if user chose CDR-only

`ranking` maps to concrete knobs:
- `exploit` — keep only variants scoring ≥ best; AntiFold temperature 0.1; AbLang2: minimal masking — only the FW region driving a known issue.
- `balanced` — keep variants within ~5% of best; AntiFold temperature 0.2 (default); AbLang2: mask multiple FW regions independently per humanized variant (e.g., FW1, then FW3 in separate runs).
- `explore` — keep variants within ~15% of best AND enforce minimum pairwise Hamming distance (e.g., ≥ 3) in the kept set; AntiFold temperature 0.4; AbLang2: aggressive masking — try more FW regions on the heavy chain (and light), broader spans, and different region combinations to widen the pool.

Generate diversity **across ALL humanized variants from Step 2** — not just a single lead. Each humanized framework variant (e.g., hv1/kv1, hv3/kv3, hv4/kv1) is a starting point for diversity generation. This maximizes the chance of finding the best combination.

**Seed-level binding-risk check (do this BEFORE pouring generation budget into a seed).** A humanness (Step 2) or liability-fix (Step 4) mutation that sits next to a CDR is carried by *every* candidate you then generate from that seed — so catch it at the seed, not only at the pre-selection screen. These edits are framework substitutions, so you do NOT need a structure per seed: map each seed's mutated IMGT positions onto the **parental structure** (already on hand) and apply the same CDR-proximity test as the structural binding-risk screen below (side-chain heavy atoms within `CUT` 4.5 Å of a CDR loop, risky chemistry). If a seed carries a CDR-proximal risky mutation, **branch it**: carry BOTH the original seed and a reverted / AbLang2-re-rolled seed forward into diversity generation, so genuinely different solutions at that position are explored from the start rather than grafted on at the end. (This is the early half of the two-touchpoint screen — the pre-selection screen below catches mutations the diversity tools introduce later.)

Choose from the strategies below **based on what is needed** — do NOT run all of them by default.

#### Pre-flight diagnosis (uses Step 4b output):

Before launching any diversity scan that targets a specific chain, re-check which chain drives each remaining TAP flag. Use the same diagnosis from Step 4b. If a flag is VH-driven, do not run VL-only diversity expecting to clear it; if VL-driven, do not run VH-only. The model and tools have no awareness of cross-chain causation — they happily generate hundreds of candidates that all inherit the same flag from the unchanged chain.

#### Always do (do NOT skip any of these):
1. **Framework diversity** — should already have variants from Step 2 across multiple V-gene families.
2. **Score all candidates** — `humatch_classify`, `run_tap`, `check_liabilities`.
3. **Structure & clustering** — `predict_structure` on top candidates → `run_space2` to cluster by structural similarity. Select diverse representatives.
4. **AbLang2 scoring** — `ablang2_score` to evaluate residue likelihoods at non-germline positions.

#### Exploration strategy — generate broadly, then filter:

When the user requests N diverse sequences, do NOT just generate N and stop. Instead:
1. **Over-generate** — produce 2-3× the requested count using multiple tools and starting variants.
2. **Score everything** — run `humatch_classify`, `check_liabilities` on all generated candidates.
3. **Filter** — remove candidates that regress below the humanization baseline.
4. **Rank & select** — pick the top N from the full pool, prioritizing diversity (different frameworks, different light chains, different fix combinations).

This ensures you are exploring the full space and selecting the best, rather than accepting whatever N sequences come out first.

#### MANDATORY diversity tools — do NOT skip these:

| Tool | When to use                                                                                                                                                                                                                                                                                                                                                            | CDR preservation |
|------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------|
| **`run_lichen`** | **ALWAYS use.** Generate alternative light chains with different V-gene families. **Default: no `germline_seed` constraint** (unconstrained V-gene). Use `germline_seed` (e.g., `["IGKV1"]`, `["IGKV3"]`) optionally to steer toward specific V-gene families for (a) explicit framework diversity (b) to explore alternative sequences of a V-gene that already produced a good hit (c) to stay CLOSE to the parental / fit a tight mutation budget, set `germline_seed = parental's V-gene family` (e.g., parental IGKV1-12 → `["IGKV1-12"]`). When outputs must be pairwise-unique in BOTH VH and VL (or user set `cross_pair=false`): iterate LICHEN over a SET of DISTINCT VH inputs. | **Default:** pass original light CDRs via `cdrs` parameter to preserve binding. May omit `cdrs` only when CDRs themselves are the source of a serious problem. |
| **`ablang2_score`** with `mask_positions` | **ALWAYS use for diversity.** Mask FW positions (e.g., all of FW3, half FW3, FW1..) on multiple humanized variants to get alternative framework residues. This is a REQUIRED diversity step, not just scoring. Use for: (a) fixing a specific problematic area, (b) targeted position diversity. Example: mask all FW3 positions to explore alternative FW3 sequences. | Only masked positions change; rest of sequence preserved. |

**AbLang2 small-mutation-count technique (1-5 positions, targeted):** for variants that stay close to the parental, prefer **small mask sets (1-5 FW positions per variant)** over broad whole-region masks. Generate a large *pool* of small-mask variants by sampling many subsets, not by widening any single mask. Target the masks at positions that drive the antibody's specific issues — for example, FWH3 C-terminal (IMGT ~85-95) and FWH4 N-terminal (~109-118) for PPC/PNC patches, since those flank CDR-H3 and dominate charge-patch behaviour. To force a meaningful mutation when AbLang2's top-1 prediction equals the current residue, take `top_predictions[1]` (top-2) instead; this guarantees a real edit at every masked position rather than silently leaving the residue unchanged. Small-mask outputs keep total mutation count low (often 1-5 vs the humanised seed; 4-10 vs parental for default-seed scans), preserve the binding architecture in structure clustering, and explore many distinct VHs per call. Match mask size and pool size to the campaign's mutation budget and the number of unique outputs needed: when the goal is diversity, start with bigger coordinated patches and narrow to smaller masks only as needed — biasing small from the outset, or under-generating, wastes budget headroom and yields too few genuinely distinct candidates.

#### Additional tools (use when needed):

| Tool | When to use | CDR preservation |
|------|-------------|------------------|
| **`run_antifold`** | Want CDR sequence diversity (e.g., alternative CDR residues for a problematic CDR). **Use on CDR regions only** — do NOT use on framework regions. AntiFold is trained on SAbDab (41% mouse structures) and routinely proposes non-human framework residues that undo humanization. | CDR targeting: follow CDR Conservation rules (Core Principle #1). |
| **`run_piggen`** (`developable=True`) | User explicitly requests de novo chains, or a serious CDR problem that cannot be fixed by targeted mutations | **Cannot preserve CDRs** — generates entire chains de novo. Always label `binding_risk = "high (de novo CDRs)"` |
| **`ablang_restore`** | AbLang v1 — single-chain, germline-biased. Use to restore missing/truncated residues (Step 1), or as a germline-leaning alternative to AbLang2 masking when only one chain is available or germline-focused residue suggestions are wanted at masked FW positions. Mark missing residues with `*` or pass `mask_positions` (1-indexed). | Only masked/missing positions change — rest of sequence preserved. CDR-safe as long as masks stay in framework. |

**Key rules:**
- **Apply diversity tools to ALL humanized variants from Step 2**, not just the single best. Different starting frameworks can yield different optimal variants.
- **No fixed order** — choose tools based on what the antibody needs. However, when CDR issues exist, try AntiFold with minimal CDR changes first before considering more aggressive approaches.
- **Never replace CDRs without improving them.** If a CDR has a problem and you cannot fix it, keep the original CDR. A different CDR that has the same (or new) issues is strictly worse — you lose binding specificity for no gain. Only accept a CDR change if it actually resolves the problem.
- **p-IgGen and AntiFold on CDRs are NOT default steps.** Only use when a specific problem requires it or the user asks.
- **Do NOT use AntiFold on frameworks.** It undoes humanization. For framework diversity, use Humatch with different `target_gene` values (Step 2) or AbLang2 masking.

#### Minimum diversity generation:

Generate at least 2-3× the requested count (N) in total across all tools and strategies. Filter on the fly — score and check liabilities as you generate, discard or fix bad variants as they come. The final pool after filtering may be smaller than 2-3×N, that's fine — the point is to explore broadly before selecting.
For framework diversity, always use both **LICHEN** and **AbLang2 masking**. Use additional diversity tools as relevant for the case — consider what each tool offers and pick the ones that address the antibody's specific needs. Cross-pairing VH × VL combinations is **opt-in** — only do it when `diversity_config.cross_pair=true`, or when the pool is too small after filtering and the user has agreed to widen it.
- Liability point fixes (e.g., M53L) count as **refinements**, not diversity — don't count them toward the diversity target.
- Diversity tools can introduce new liabilities — always score and fix after each diversity step, not just at the end.

#### Structural binding-risk screen (antigen binding) — before final selection

Diversity tools introduce framework and light-chain mutations with no awareness of 3-D proximity to the binding loops. A residue that is nominally "framework" but sits *spatially* next to a CDR — especially **CDR-H3** — can perturb loop conformation and hurt binding. Screen for this before selecting.

**Scope: CDR proximity only.** Do NOT screen the VH–VL interface here — antigen binding is the priority, and an interface constraint over-constrains the pool and suppresses diversity. (Interface packing is already handled at selection time by `ab-diversity-select`.)

Reuse the structure-aware definition from the **`ab-diversity-select`** skill (no separate script invocation required):
1. You already have structures for top candidates (`predict_structure`, "Always do" #3). Predict any missing ones.
2. For each mutation a candidate carries vs the parental, assign its role using **side-chain heavy atoms**: if the side chain (WT *or* mutant) is within `CUT` (4.5 Å) of any CDR loop (IMGT 27-38 / 56-65 / 105-117, both chains), the position is **CDR-supporting** (the `cdr` role in the skill's structural mode).
3. Flag the mutation as an **antigen-binding risk** when it is BOTH CDR-supporting AND a risky chemistry change (charge flip, hydrophobic↔hydrophilic, or extreme small↔large size). Conservative subs at CDR-supporting positions are logged but low-priority.

For every flagged mutation — **Core Principle #4 applies** — generate at least one **alternative-solution** variant, even if the residue came from humanisation or LICHEN:
- **Re-roll:** re-run `ablang2_score` masking that single position; take a different `top_predictions` entry (skip the flagged residue and any risky-chemistry / liability-creating option). For a LICHEN-introduced light-chain residue, mask that position on the LICHEN light and substitute AbLang2's alternative.
- **Revert:** `mutate_sequence` back to the original/parental (or humanised-seed) residue.
- Score each alternative (`humatch_classify`, `check_liabilities`) and re-confirm the issue you were originally fixing did not return.

Keep both the flagged variant and its alternative(s) in the pool. The final set may retain *some* candidates with a flagged mutation, but wherever a viable lower-risk alternative exists, the final N **must** include it — diverse solutions at a risky position beat N copies of the same risky choice. Log every flagged position, its contact distance, and the alternatives generated in `optimization_log.txt`.

#### Reflection checkpoint:

Before moving to final selection, go through each item. If a check fails, take the action — do NOT proceed to final selection until all are addressed.

- **`diversity_config` missing from `state.json`?** → You skipped the mandatory opening prompt. STOP — ask the user the three diversity questions now. Do NOT proceed to final selection with any variants generated before the config was set; regenerate any diversity that was produced without user-approved config.
- **Pool size < 2× requested count?** → You MUST generate more candidates before proceeding. Run additional LICHEN seeds until the pool reaches at least 2× the requested count. This is a hard gate — do NOT move to final selection until this is met.
- **< 3 VH or < 2 VL gene families represented?** → Run diversity tools on the missing frameworks. If a framework was dropped due to TAP flags, attempt to rescue it first.
- **Only used 1 diversity tool?** → You MUST run a second one. LICHEN and AbLang2 masking are both mandatory.
- **Did diversity generation introduce new liabilities?** → If you haven't checked, check now. Run `check_liabilities` on diversity-generated candidates. If new liabilities found, run `suggest_liability_fixes` and apply safe fixes.
- **Did any tool mutate a CONSERVED fold residue? (MANDATORY — easy to miss)** → Audit EVERY final with ANARCI (IMGT scheme): the fold-criticality positions **VH/VL C23, C104** (intra-domain disulfide) and **VH/VL W41, VH W118** (canonical fold Trp) must be intact (== parental). Every diversity generator MUST exclude {23,41,104,118} (both chains) from its mutable/mask set; if a violation is found post-hoc, revert the position to the conserved residue and re-verify all scores.
- **Free / unpaired cysteine introduced? (MANDATORY — easy to miss)** → Count cysteines per chain on EVERY final: each chain must have **exactly 2** (the C23–C104 disulfide), same as parental. A 3rd (odd) Cys = free thiol → disulfide scrambling/dimerization; it is NOT caught by TAP, CNN, the conserved-residue check, or `check_liabilities` (no free-Cys motif). Sources seen: (a) `humatch_humanise` can put a spurious Cys at the FW4 C-terminus (audit the seed too, not just diversity outputs); (b) AbLang2/AntiFold forced edits can pick C. Diversity generators MUST never substitute *to* Cys; if found post-hoc, revert (terminal→parental Ser; stray framework→seed residue) and re-verify all scores.
- **Not enough all-green TAP candidates among finals?** → TAP-scoring is iterative, not one-shot. If your first TAP batch yielded fewer all-greens than your target N, you MUST score the **next batch** from the pool (e.g., the next 25–30 candidates ranked by CNN_P / diversity score). Repeat until one of these holds: (a) you have enough all-green candidates to fill N, (b) the filtered pool is exhausted, OR (c) every remaining amber candidate in the final set has per-candidate justification per the filtering rule below. **Stopping after the first batch with insufficient greens is not acceptable.** Save each iteration as `tap_batch_<round>.csv` so the loop is auditable. For amber candidates you nonetheless want to keep, try targeted fixes (compensatory FW mutations) before retaining.
- **Any amber/red TAP flag without a documented fix attempt?** → You MUST go back and either attempt to fix it or document specifically why it cannot be fixed.
- **Any CDR edit without a paratope check logged?** → You MUST run `predict_structure` → `run_paragraph` now and verify the edit is safe. If the position is paratope, revert the edit.
- **Any CDR-proximal risky mutation (from the structural binding-risk screen) without an alternative-solution variant in the pool?** → Core Principle #4: re-roll it with AbLang2 at that position or revert it, score the alternative, and add it before final selection. Do NOT fill N with multiple copies of the same flagged mutation when an alternative exists.
- **Do all (or most) finals carry the SAME fix / the same shared mutation set?** → A monolithic fix is a single point of failure. You MUST generate at least 2–3 mechanistically different fixes (different chemistry, positions, or chain — see 4b) and distribute them across the set, then re-verify user constraints on each. This covers any kind of fix.
- **Any critical (interface) or moderate (CDR-supporting) risk mutation in the final set without an alternative?** → For every such position (TAP-fix mutations included), you MUST produce and include at least one alternative-solution variant (re-roll at a solvent position / revert / different fix mechanism), score it (TAP + CNN), and keep it alongside, so the user has a genuinely different, lower-risk option there.

#### Filtering & output:

**Filtering rule:** Only include final candidates that are equal to or better than the best humanized variant (from Step 2) across key metrics (TAP flags, liabilities, binding risk). Discard any candidate that regresses below the humanization baseline. Candidates with `binding_risk = "high"` should only be included if the user requested de novo generation or a serious CDR problem justified it.

**Per-candidate justification gate.** Before saving the final CSV, for *every* amber/red TAP flag in your final set you MUST log in `optimization_log.txt`:
1. The flag (e.g., `PPC=amber`) and which candidates carry it.
2. The baseline humanized variant that was clean on this flag (cite by name, e.g., *"hv1_kv1 was all-green on PPC"*).
3. The specific reason this amber candidate was kept over substituting in a pool member that's all-green on this flag — e.g., *"no all-green alternative in pool with VL_family=kv3 representation."*

A blanket *"PPC is clinical-acceptable"* is not sufficient. The justification must be candidate-specific and reference what was actually checked in the pool. If you cannot satisfy points 2 and 3, the candidate must be replaced with a pool member that is all-green on that flag (run another TAP batch per the iterative rule above if the current pool has no green alternative).

When the user requests N candidates, return exactly N (ranked best-first). When no specific count is requested, provide at least 5 diverse candidates, ranked with rationale.

---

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
2. **Suggest relevant tools** — Present options with brief explanations. Let the user choose.
3. **Run and interpret** — Execute via operators, explain what results mean, flag concerns.
4. **Suggest next steps** — As options, not actions.

### Rules

- Always validate sequences with `anarci_number` first.
- Always use tools — never guess results.
- Interpret results for the user — don't just dump tool output.
- Log what you did and why.
