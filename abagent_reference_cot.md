# ABagent Quick Reference

## Environment Setup

**Project directory:** `/scratch/fast/ziv/ABagent/`
Installed: Humatch, ANARCI, ImmuneBuilder, AntiFold, AbLang, AbLang2, LICHEN, p-IgGen, SPACE2, Paragraph, SCALOP, KA-Search, pandas, numpy.
TAP runs via singularity at `/ceph/opig-shared/datasets/SAbBox/singularity/sabbox.sif`.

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
execute_anarci_number(sequence: str, chain_name: str = "Chain") -> dict
# Returns: is_antibody, chain_type (H/K/L/A/B), species, cdrs, germlines, sequence_quality

execute_humatch_classify(heavy=None, light=None, csv_file=None, heavy_col="heavy", light_col="light", name_col=None) -> dict
# Single mode: heavy + light -> cnn_h, cnn_l, cnn_p
# Batch mode: csv_file -> output CSV with scores

execute_humatch_humanise(heavy=None, light=None, csv_file=None, heavy_col="heavy", light_col="light", output_file=None) -> dict
# Single: -> humanized_heavy, humanized_light, cnn_h, cnn_l, cnn_p, edits
# Batch: csv_file -> output CSV

execute_predict_structure(heavy=None, light=None, output_name=None, antibodies=None) -> dict
# Single: heavy + light -> pdb_file
# Batch: antibodies=[{name, heavy, light}, ...] -> output_dir with PDBs
# Returns mean_bfactor: mean per-residue RMSPE (Å). Lower = confident. Per-residue >1 Å = likely inaccurate.

execute_run_tap(heavy: str, light: str) -> dict
# Returns: tap_results with Flags (L, PSH, PPC, PNC, SFvCSP), charge data

execute_run_antifold(pdb_file: str, num_sequences=10, temperature=0.2, regions="CDR1 CDR2 CDR3") -> dict
# Returns: fasta_file, sequences[{header, sequence}] (VH/VL separated by /)
# Regions: CDR1 CDR2 CDR3 | CDRH1-3 | CDRL1-3 | FW1-4 | FWH1-4 | FWL1-4 | all allH allL
# Temperature: 0.10-0.15=conservative, 0.20=default, 0.25-0.30=moderate, >0.30=caution

execute_check_liabilities(sequence: str, chain_name: str = "Chain") -> dict
# Returns: total_liabilities, liabilities[{liability, count, motifs_found[{motif, imgt_positions}], risk}]

execute_suggest_liability_fixes(sequence: str, chain_name: str = "Chain") -> dict
# Returns: suggestions[{liability, motif, imgt_positions, region, suggested_fixes[{mutation, risk}]}]

execute_mutate_sequence(sequence: str, mutations: str, chain_name: str = "Chain") -> dict
# mutations format: "D30N, E95Q" (orig_aa + IMGT_pos + new_aa)

execute_ablang_restore(sequence: str, chain_type: str = "heavy", mask_positions: list = None) -> dict
# AbLang v1: single-chain, germline-focused. Best for restoring missing/truncated residues.
# Mark missing with '*' or provide mask_positions (1-indexed).

execute_ablang2_score(heavy: str, light: str, mask_positions_heavy=None, mask_positions_light=None) -> dict
# AbLang2: paired VH/VL, NGL-focused. Better for scoring mutations away from germline.

execute_run_lichen(heavy: str, n=10, germline_seed=None, filtering=None, custom_seed=None, cdrs=None) -> dict
# Generate light chains for a heavy chain.
# germline_seed: e.g. ["IGKV1"] to constrain V-gene family
# filtering: ["redundancy", "diversity", "ANARCII", "Humatch", "AbLang2"]
# cdrs: [CDRL1, CDRL2, CDRL3] — use None for positions to generate freely

execute_run_piggen(heavy=None, light=None, n=10, temperature=1.2, developable=False) -> dict
# Modes: heavy only → generate light; light only → generate heavy; neither → de novo; both → score
# developable=True uses developability-optimized model

execute_run_space2(pdb_files: list, cutoff=1.25, n_jobs=-1) -> dict
# Cluster antibodies by structural CDR similarity. Requires ≥2 IMGT-numbered PDBs (chain IDs H/L).

execute_run_paragraph(pdb_file: str, heavy_chain="H", light_chain="L") -> dict
# Predict paratope from structure. Returns binding_residues (probability ≥ 0.734).

execute_run_scalop(sequence: str) -> dict
# Assign canonical forms to CDR loops. Accepts VH or VL or VH/VL joined by '/'.

execute_run_kasearch(sequences: list, chain="Heavy", species="Any", regions=["whole"], length_matched=[False], keep_best_n=10, database="oasdb-tiny") -> dict
# Search OAS for similar antibodies. regions: ["whole"], ["cdrs"], ["cdr3"]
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

---

## Gated Optimization Workflow

Each step gates the next — do NOT skip ahead.

### Step 0: Chain-of-Thought Protocol — MANDATORY

**Before every tool call, mutation, or workflow transition, you MUST write a structured reasoning plan.** This step is not a one-time gate — it applies continuously throughout the entire workflow. Every action in Steps 1-5 must be preceded by a PLAN block.

#### The PLAN Block

Before each tool call or mutation, write a `PLAN:` block in this exact format:

```
PLAN:
  GOAL: <What am I trying to achieve with this specific action?>
  CONTEXT: <What do I know so far? Key metrics, flags, sequences from prior steps.>
  ACTION: <Exact tool call or mutation I will execute, with parameters.>
  RATIONALE: <Why this action and not an alternative? What principle or rule justifies it?>
  EXPECT: <What result do I expect? What would success vs. failure look like?>
  FALLBACK: <If it fails or the result is unexpected, what will I do next?>
```

**Rules:**

1. **One PLAN per action.** Each tool call or mutation gets its own reasoning block. Do not batch.
2. **No tool calls without a PLAN.** If you are about to call a tool, stop and write the PLAN first.
3. **Plans are visible to the user.** Write them in plain English. They serve as a live audit trail.
4. **Update the plan when surprised.** If a tool result contradicts your EXPECT, write a `REPLAN:` block before proceeding:
   ```
   REPLAN:
     SURPRISE: <What was unexpected?>
     REVISED_UNDERSTANDING: <How does this change my picture?>
     NEXT_ACTION: <What should I do instead?>
   ```

#### STEP_PLAN Blocks

At the start of each workflow step (Steps 1-5), write a higher-level `STEP_PLAN:` that outlines the full step before diving into individual PLAN blocks:

```
STEP_PLAN: Step N — <Step Name>
  STATE: <Summary of all variants/data carried forward from prior steps.>
  OBJECTIVE: <What this step must accomplish.>
  SEQUENCE_OF_ACTIONS: <Ordered list of tool calls planned for this step.>
  DECISION_CRITERIA: <How I will decide what passes vs. fails this gate.>
```

#### REFLECTION Blocks

At major decision points (end of Step 4, end of Step 5, before final output), write a `REFLECTION:` block:

```
REFLECTION:
  WHAT_I_DID: <Actions taken since last reflection.>
  WHAT_WORKED: <Which actions improved metrics.>
  WHAT_DIDN'T: <Which actions failed or regressed metrics.>
  CURRENT_STATE: <Best metrics across all variants.>
  NEXT_PRIORITY: <What should I focus on next and why.>
```

#### Optimization Log

All PLAN, REPLAN, and REFLECTION blocks must also be written to `optimization_log.txt`. This log is the primary audit trail — it should read like a lab notebook with explicit reasoning at every step.

---

### Step 1: Validate Input

Run `anarci_number` on both chains.
- **STOP** if `is_antibody=false` — tell user: "Not a valid antibody variable domain"
- **STOP** if chain_type is A or B — it's a TCR, antibody tools cannot be used
- If `sequence_quality="INCOMPLETE"` — use `ablang_restore` to fill missing residues, then re-validate
- If both chains are the same type, flag the mismatch
- Note chain types (H, K, L) and species
- If only heavy chain provided, generate light chains with `run_lichen` or `run_piggen`

### Step 2: Humanize

Run `humatch_classify` to assess humanness (CNN_H, CNN_L, CNN_P: 0-1).
Thresholds: <0.5 low, 0.5-0.8 moderate, >0.8 good, >0.9 excellent.

If CNN_H or CNN_L < 0.5: humanize with `humatch_humanise`. `humatch_humanise` modifies framework regions to resemble human germline while preserving CDRs (especially CDR-H3).

**Framework diversity — use multiple therapeutic V-gene families:**
1. Run `humatch_humanise` with default settings (auto-selected V-gene)
2. Re-run with explicit `target_gene_H`/`target_gene_L` for additional families:
   - Heavy: **hv1, hv3, hv4** (IGHV3 most frequent in therapeutics, then IGHV1, IGHV4; Jayaram et al. 2021 PNAS)
   - Light (kappa): **kv1, kv3** (IGKV1-39, IGKV3-11 are top therapeutic kappa genes)
   - Light (lambda): **lv1, lv3** (if original is lambda)
3. Keep variants with CNN_P > 0.8

Do NOT run liabilities or TAP yet — humanization changes the sequence.

### Step 3: Assess Developability

Run `run_tap` and `check_liabilities` on each humanized variant. Then proceed to Step 4 to fix issues.

### Step 4: Fix Issues

**Priority order:** Directed liability fixes → Framework compensation for TAP → CDR fixes (last resort)

#### 4a. Directed Liability Fixes (first — fast, safe)
1. `suggest_liability_fixes` → choose safest fix per liability (prefer FW over CDR fixes)
2. Apply with `mutate_sequence` one at a time
3. Re-run `check_liabilities` + `humatch_classify` after each fix

#### 4b. TAP Flag Remediation

**Diagnose first** — identify what drives the flag:
- **SFvCSP:** Compare Net Heavy vs Light Fv Charge → identify extreme chain. Check `Linear_Charge_xCDR` vs total Fv charge to determine if CDR-driven or FW-driven.
- **PSH:** Check `Patch_Hydrophob_CDR` — look for W/F/Y/L/I/V clusters per CDR.
- **PPC/PNC:** Check `Patch_Pos/Neg_Charge_CDR` — find K/R/H or D/E clusters per CDR.

**Fix priority for charge flags:**
1. **Compensatory FW changes first** — add opposite charge in framework to balance. Use `mutate_sequence` or AntiFold on FW regions only.
2. **CDR fixes second** — only if FW compensation is insufficient AND TAP diagnostics confirm the CDR is the source. Follow CDR Conservation rules (Core Principle #1).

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
- Stop when: all TAP green and liabilities acceptable, OR no improvement after 2 consecutive attempts

### Step 5: Diversify & Select

Generate diversity **across ALL humanized variants from Step 2** — not just a single lead. Each humanized framework variant (e.g., hv1/kv1, hv3/kv3, hv4/kv1) is a starting point for diversity generation. This maximizes the chance of finding the best combination.

Choose from the strategies below **based on what is needed** — do NOT run all of them by default.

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

| Tool | When to use | CDR preservation |
|------|-------------|------------------|
| **`run_lichen`** | **ALWAYS use.** Generate alternative light chains with different V-gene families. **Default: no `germline_seed` constraint** (unconstrained V-gene). Use `germline_seed` (e.g., `["IGKV1"]`, `["IGKV3"]`) optionally to steer toward specific V-gene families for diversity. | **Default:** pass original light CDRs via `cdrs` parameter to preserve binding. May omit `cdrs` only when CDRs themselves are the source of a serious problem. |
| **`ablang2_score`** with `mask_positions` | **ALWAYS use for diversity.** Mask FW positions (e.g., all of FW3) on multiple humanized variants to get alternative framework residues. This is a REQUIRED diversity step, not just scoring. Use for: (a) fixing a specific problematic area, (b) targeted position diversity. Example: mask all FW3 positions to explore alternative FW3 sequences. If CUDA OOM occurs, wait for GPU to free up and retry — do NOT skip. | Only masked positions change; rest of sequence preserved. |

#### Additional tools (use when needed):

| Tool | When to use | CDR preservation |
|------|-------------|------------------|
| **`run_antifold`** | Want CDR sequence diversity (e.g., alternative CDR residues for a problematic CDR). **Use on CDR regions only** — do NOT use on framework regions. AntiFold is trained on SAbDab (41% mouse structures) and routinely proposes non-human framework residues that undo humanization. | CDR targeting: follow CDR Conservation rules (Core Principle #1). |
| **`run_piggen`** (`developable=True`) | User explicitly requests de novo chains, or a serious CDR problem that cannot be fixed by targeted mutations | **Cannot preserve CDRs** — generates entire chains de novo. Always label `binding_risk = "high (de novo CDRs)"` |

**Key rules:**
- **Apply diversity tools to ALL humanized variants from Step 2**, not just the single best. Different starting frameworks can yield different optimal variants.
- **No fixed order** — choose tools based on what the antibody needs. However, when CDR issues exist, try AntiFold with minimal CDR changes first before considering more aggressive approaches.
- **Never replace CDRs without improving them.** If a CDR has a problem and you cannot fix it, keep the original CDR. A different CDR that has the same (or new) issues is strictly worse — you lose binding specificity for no gain. Only accept a CDR change if it actually resolves the problem.
- **p-IgGen and AntiFold on CDRs are NOT default steps.** Only use when a specific problem requires it or the user asks.
- **Do NOT use AntiFold on frameworks.** It undoes humanization. For framework diversity, use Humatch with different `target_gene` values (Step 2) or AbLang2 masking.

#### Minimum diversity generation:

Generate at least 2-3× the requested count (N) in total across all tools and strategies. Filter on the fly — score and check liabilities as you generate, discard or fix bad variants as they come. The final pool after filtering may be smaller than 2-3×N, that's fine — the point is to explore broadly before selecting.
For framework diversity, always use both **LICHEN** and **AbLang2 masking**. Use additional diversity tools as relevant for the case — consider what each tool offers and pick the ones that address the antibody's specific needs. Cross-pair all VH × VL combinations — don't just keep the pairs as generated.
- Liability point fixes (e.g., M53L) count as **refinements**, not diversity — don't count them toward the diversity target.
- Diversity tools can introduce new liabilities — always score and fix after each diversity step, not just at the end.

#### Reflection checkpoint:

Before moving to final selection, pause and check:
- How many **unique framework combinations** (distinct V-gene pairs) do I have?
- How many **unique VH** and **unique VL** sequences?
- Is the pool at least 2-3× the requested count?
- Did I use multiple tools/strategies, or just one?
- Did diversity generation introduce new liabilities that need fixing?
- For each amber/red TAP flag: did I **diagnose and attempt to fix it**? Do ALL my final candidates have all-green TAP flags?

If the answer to any of these is unsatisfactory, go back and generate or fix more before selecting.

#### Filtering & output:

**Filtering rule:** Only include final candidates that are equal to or better than the best humanized variant (from Step 2) across key metrics (TAP flags, liabilities, binding risk). Discard any candidate that regresses below the humanization baseline. Candidates with `binding_risk = "high"` should only be included if the user requested de novo generation or a serious CDR problem justified it.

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
| N-terminal Glu | E at pos 1 | E→Q |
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
| binding_risk | you assess | "none", "low", "moderate (reason)", "high (reason)" |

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
