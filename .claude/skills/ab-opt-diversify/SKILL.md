---
name: ab-opt-diversify
description: >-
  Diversify antibody variants, either on its own or as Step 5 of the gated
  optimization campaign. Use when the user asks to generate N diverse antibody
  candidates, explore alternative frameworks or light chains, widen a candidate
  pool, or diversify VH/VL while preserving binding. Asked on its own it is
  this skill alone, on the sequences given, with no campaign intake; its own
  three-question diversity gate below still applies. Opens with the
  MANDATORY three-question diversity gate (regions / ranking / cross-pair),
  writes diversity_config, over-generates with LICHEN and AbLang2 masking (plus
  AntiFold/p-IgGen when needed), runs the seed-level and structural
  binding-risk screens, works through the reflection checkpoint, and writes the
  filtered pool + gate evidence to state.json["gates"]["diversify"]. Hand the
  pool to ab-diversity-select for final N selection.
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Step 5 — Diversify

Fourth phase of the gated optimization workflow (spine in `abi_reference.md`).
Runs after `ab-opt-developability-fix`; feeds `ab-diversity-select` for the final
pick. Governed by Core Principles #1 (CDR Conservation), #4 (Generated Residues
Are Not Final), and #5 (No Universal Fix).

## MANDATORY FIRST ACTION — ask the user three questions (one prompt)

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

## Pre-flight diagnosis (uses Step 4b output)

Before launching any diversity scan that targets a specific chain, re-check which chain drives each remaining TAP flag. Use the same diagnosis from Step 4b. If a flag is VH-driven, do not run VL-only diversity expecting to clear it; if VL-driven, do not run VH-only. The model and tools have no awareness of cross-chain causation — they happily generate hundreds of candidates that all inherit the same flag from the unchanged chain.

## Always do (do NOT skip any of these)
1. **Framework diversity** — should already have variants from Step 2 across multiple V-gene families.
2. **Score all candidates** — `humatch_classify`, `run_tap`, `check_liabilities`.
3. **Structure & clustering** — `predict_structure` on top candidates → `run_space2` to cluster by structural similarity. Select diverse representatives.
4. **AbLang2 scoring** — `ablang2_score` to evaluate residue likelihoods at non-germline positions.

## Exploration strategy — generate broadly, then filter

When the user requests N diverse sequences, do NOT just generate N and stop. Instead:
1. **Over-generate** — produce 2-3× the requested count using multiple tools and starting variants.
2. **Score everything** — run `humatch_classify`, `check_liabilities` on all generated candidates.
3. **Filter** — remove candidates that regress below the humanization baseline.
4. **Rank & select** — pick the top N from the full pool, prioritizing diversity (different frameworks, different light chains, different fix combinations).

This ensures you are exploring the full space and selecting the best, rather than accepting whatever N sequences come out first.

## MANDATORY diversity tools — do NOT skip these

| Tool | When to use                                                                                                                                                                                                                                                                                                                                                            | CDR preservation |
|------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------|
| **`run_lichen`** | **ALWAYS use.** Generate alternative light chains with different V-gene families. **Default: no `germline_seed` constraint** (unconstrained V-gene). Use `germline_seed` (e.g., `["IGKV1"]`, `["IGKV3"]`) optionally to steer toward specific V-gene families for (a) explicit framework diversity (b) to explore alternative sequences of a V-gene that already produced a good hit (c) to stay CLOSE to the parental / fit a tight mutation budget, set `germline_seed = parental's V-gene family` (e.g., parental IGKV1-12 → `["IGKV1-12"]`). When outputs must be pairwise-unique in BOTH VH and VL (or user set `cross_pair=false`): iterate LICHEN over a SET of DISTINCT VH inputs. | **Default:** pass original light CDRs via `cdrs` parameter to preserve binding. May omit `cdrs` only when CDRs themselves are the source of a serious problem. |
| **`ablang2_score`** with `mask_positions` | **ALWAYS use for diversity.** Mask FW positions (e.g., all of FW3, half FW3, FW1..) on multiple humanized variants to get alternative framework residues. This is a REQUIRED diversity step, not just scoring. Use for: (a) fixing a specific problematic area, (b) targeted position diversity. Example: mask all FW3 positions to explore alternative FW3 sequences. | Only masked positions change; rest of sequence preserved. |

**AbLang2 small-mutation-count technique (1-5 positions, targeted):** for variants that stay close to the parental, prefer **small mask sets (1-5 FW positions per variant)** over broad whole-region masks. Generate a large *pool* of small-mask variants by sampling many subsets, not by widening any single mask. Target the masks at positions that drive the antibody's specific issues — for example, FWH3 C-terminal (IMGT ~85-95) and FWH4 N-terminal (~109-118) for PPC/PNC patches, since those flank CDR-H3 and dominate charge-patch behaviour. To force a meaningful mutation when AbLang2's top-1 prediction equals the current residue, take `top_predictions[1]` (top-2) instead; this guarantees a real edit at every masked position rather than silently leaving the residue unchanged. Small-mask outputs keep total mutation count low (often 1-5 vs the humanised seed; 4-10 vs parental for default-seed scans), preserve the binding architecture in structure clustering, and explore many distinct VHs per call. Match mask size and pool size to the campaign's mutation budget and the number of unique outputs needed: when the goal is diversity, start with bigger coordinated patches and narrow to smaller masks only as needed — biasing small from the outset, or under-generating, wastes budget headroom and yields too few genuinely distinct candidates.

## Additional tools (use when needed)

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

## Minimum diversity generation

Generate at least 2-3× the requested count (N) in total across all tools and strategies. Filter on the fly — score and check liabilities as you generate, discard or fix bad variants as they come. The final pool after filtering may be smaller than 2-3×N, that's fine — the point is to explore broadly before selecting.
For framework diversity, always use both **LICHEN** and **AbLang2 masking**. Use additional diversity tools as relevant for the case — consider what each tool offers and pick the ones that address the antibody's specific needs. Cross-pairing VH × VL combinations is **opt-in** — only do it when `diversity_config.cross_pair=true`, or when the pool is too small after filtering and the user has agreed to widen it.
- Liability point fixes (e.g., M53L) count as **refinements**, not diversity — don't count them toward the diversity target.
- Diversity tools can introduce new liabilities — always score and fix after each diversity step, not just at the end.

## Structural binding-risk screen (antigen binding) — before final selection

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

## Reflection checkpoint

Before moving to final selection, go through each item. If a check fails, take the action — do NOT proceed to final selection until all are addressed.

- **`diversity_config` missing from `state.json`?** → You skipped the mandatory opening prompt. STOP — ask the user the three diversity questions now. Do NOT proceed to final selection with any variants generated before the config was set; regenerate any diversity that was produced without user-approved config.
- **Pool size < 2× requested count?** → You MUST generate more candidates before proceeding. Run additional LICHEN seeds until the pool reaches at least 2× the requested count. This is a hard gate — do NOT move to final selection until this is met.
- **< 3 VH or < 2 VL gene families represented?** → Run diversity tools on the missing frameworks. If a framework was dropped due to TAP flags, attempt to rescue it first.
- **Only used 1 diversity tool?** → You MUST run a second one. LICHEN and AbLang2 masking are both mandatory.
- **Did diversity generation introduce new liabilities?** → If you haven't checked, check now. Run `check_liabilities` on diversity-generated candidates. If new liabilities found, run `suggest_liability_fixes` and apply safe fixes.
- **Did any tool mutate a CONSERVED fold residue? (MANDATORY — easy to miss)** → Audit EVERY final with ANARCI (IMGT scheme): the fold-criticality positions **VH/VL C23, C104** (intra-domain disulfide) and **VH/VL W41, VH W118** (canonical fold Trp) must be intact (== parental). Every diversity generator MUST exclude {23,41,104,118} (both chains) from its mutable/mask set; if a violation is found post-hoc, revert the position to the conserved residue and re-verify all scores.
- **Free / unpaired cysteine introduced? (MANDATORY — easy to miss)** → Count cysteines per chain on EVERY final: each chain must have **exactly 2** (the C23–C104 disulfide), same as parental. A 3rd (odd) Cys = free thiol → disulfide scrambling/dimerization; it is NOT caught by TAP, CNN, the conserved-residue check, or `check_liabilities` (no free-Cys motif). Sources seen: (a) `humatch_humanise` can put a spurious Cys at the FW4 C-terminus (audit the seed too, not just diversity outputs); (b) AbLang2/AntiFold forced edits can pick C. Diversity generators MUST never substitute *to* Cys; if found post-hoc, revert (terminal→parental Ser; stray framework→seed residue) and re-verify all scores.
- **Not enough all-green TAP candidates among finals?** → TAP-scoring is iterative, not one-shot. If your first TAP batch yielded fewer all-greens than your target N, you MUST score the **next batch** from the pool (e.g., the next 25–30 candidates ranked by CNN_P / diversity score). Repeat until one of these holds: (a) you have enough all-green candidates to fill N, (b) the filtered pool is exhausted, OR (c) every remaining amber candidate in the final set has per-candidate justification per the filtering rule (in `ab-diversity-select`). **Stopping after the first batch with insufficient greens is not acceptable.** Save each iteration as `tap_batch_<round>.csv` so the loop is auditable. For amber candidates you nonetheless want to keep, try targeted fixes (compensatory FW mutations) before retaining.
- **Any amber/red TAP flag without a documented fix attempt?** → You MUST go back and either attempt to fix it or document specifically why it cannot be fixed.
- **Any CDR edit without a paratope check logged?** → You MUST run `predict_structure` → `run_paragraph` now and verify the edit is safe. If the position is paratope, revert the edit.
- **Any CDR-proximal risky mutation (from the structural binding-risk screen) without an alternative-solution variant in the pool?** → Core Principle #4: re-roll it with AbLang2 at that position or revert it, score the alternative, and add it before final selection. Do NOT fill N with multiple copies of the same flagged mutation when an alternative exists.
- **Do all (or most) finals carry the SAME fix / the same shared mutation set?** → A monolithic fix is a single point of failure (Core Principle #5). You MUST generate at least 2–3 mechanistically different fixes (different chemistry, positions, or chain — see 4b in `ab-opt-developability-fix`) and distribute them across the set, then re-verify user constraints on each. This covers any kind of fix.
- **Any critical (interface) or moderate (CDR-supporting) risk mutation in the final set without an alternative?** → For every such position (TAP-fix mutations included), you MUST produce and include at least one alternative-solution variant (re-roll at a solvent position / revert / different fix mechanism), score it (TAP + CNN), and keep it alongside, so the user has a genuinely different, lower-risk option there.

## Exit gate

Before handing off to `ab-diversity-select` for final selection, confirm and write
to `state.json["gates"]["diversify"]`:

```json
"diversify": {
  "diversity_config_set": true,
  "pool_size": N,
  "requested_count": M,
  "pool_at_least_2x": true,
  "tools_used": ["run_lichen", "ablang2_score", ...],
  "vh_families": K, "vl_families": J,
  "binding_risk_screen_done": true,
  "conserved_fold_audit_clean": true,
  "free_cys_audit_clean": true,
  "reflection_checkpoint_passed": true,
  "notes": "flagged CDR-proximal mutations and the alternatives generated"
}
```

Do NOT hand off to selection unless `diversity_config` exists (user-approved), the
pool is ≥ 2× requested count, ≥2 diversity tools were used (LICHEN + AbLang2 both
mandatory), and the reflection checkpoint fully passed. `ab-diversity-select`
owns final N filtering and the per-candidate amber-flag justification.

Then hand back to the spine for the **Phase checkpoint** — present the pool summary
+ this gate object to the user and await approval before loading
`ab-diversity-select` — unless `intake_config["phase_checkpoints"] == false`.
