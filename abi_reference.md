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
`python -m abi_mcp` (MCP over stdio). Both derive their tool list from these
signatures via `abi_tools.py`.

## Tool Signatures

```python
execute_anarci_number(sequence: str, chain_name: str = "Chain") -> dict  # CPU | 0 MB GPU | ~0.4s
# Returns: is_antibody, chain_type (H/K/L/A/B), species, cdrs, germlines, sequence_quality
# species is the species of the best-matching germline HMM. Upstream: "we do not recommend using
#   ANARCI as your primary species annotation tool" — report it as an indication, not a finding.

execute_anarcii_number(sequence: str, chain_name="Chain", seq_type="unknown", mode="accuracy", cpu=True) -> dict  # CPU | 0 MB GPU | ~1s
# ANARCII (Greenshields-Watson et al. 2026) — the alignment-free ML successor to ANARCI.
# Returns the same shape as execute_anarci_number PLUS score/query_start/query_end/scheme,
# MINUS species and germlines (ANARCII does not assign either).
# Numbers what v1 rejects: nanobodies (VHH), shark VNARs, TCRs, truncated and engineered scaffolds.
# seq_type: "unknown" (DEFAULT — auto-detects across models) | "antibody" | "tcr" | "vhh"/"vnar"/"shark".
#   A specific seq_type FORCES that model — passing "tcr" for a nanobody returns a spurious TCR
#   chain type with a confident score. Keep "unknown" unless the input class is already known.
# mode: "accuracy" (default) | "speed".
# Failure is reported IN-BAND: success=True, is_antibody=False, chain_type=None, with the reason
# in `message` (ANARCII returns chain_type "F" + an error string rather than raising).
# A VHH/VNAR numbers as chain_type "H", indistinguishable from a conventional VH — the result
# carries a `note` saying so. Re-run with seq_type="vhh" to confirm a nanobody.
#
# WHICH TO USE: species or germline needed -> anarci_number. Anything non-conventional
# (nanobody/VNAR/TCR/truncated), or accurate CDRs with insertions -> anarcii_number.

execute_humatch_classify(heavy=None, light=None, csv_file=None, heavy_col="heavy", light_col="light", name_col=None) -> dict  # GPU | ~700 MB | ~8s
# Single mode: heavy + light -> cnn_h, cnn_l, cnn_p, v_gene_h, v_gene_l
# Batch mode: csv_file -> output CSV with scores
# v_gene_h / v_gene_l are the top-scoring V-genes ("hv3", "kv4") — feed them to
#   humatch_humanise's target_gene_H / target_gene_L to steer framework diversity.
# The batch CSV has per-V-gene columns but no CNN_H/CNN_L; the wrapper takes the best-scoring
#   gene per chain, so batch cnn_h/cnn_l are derived while single mode reads Humatch's own.

execute_humatch_humanise(heavy=None, light=None, csv_file=None, heavy_col="heavy", light_col="light", output_file=None, target_gene_H=None, target_gene_L=None) -> dict  # GPU | ~1.7 GB | ~25s typical, up to several min on heavily-mouse inputs (CNN_H < 0.2)
# Single: -> humanized_heavy, humanized_light, cnn_h, cnn_l, cnn_p, edits
# Batch: csv_file -> output CSV
# target_gene_H / target_gene_L: force a V-gene family ("hv1", "hv3", "kv1", "lv3", ...). This is
#   the framework-diversity lever — the same parental humanised to hv1 vs hv3 gave 27 residue
#   differences, both landing on the requested gene at CNN_H ~0.998. Left None, Humatch picks.

execute_run_humab(heavy=None, light=None, name="humab", score_only=True, vgene_h=None, vgene_l=None, threshold_h=None, threshold_l=None) -> dict  # runs in sabbox.sif | score ~15s | humanise: minutes (RF-based, scales with #mutations needed; slower without a free GPU)
# Hu-mAb (Marks et al. 2021): per-V-gene Random-Forest humanness scoring + humanisation. Runs INSIDE the SAbBox container (OPIG-internal; TAP no longer uses it); the RF models are bind-mounted from sabbox_local/data/humab_models — no venv install.
# score_only=True (DEFAULT — the humanness CHECK): per chain -> {is_human, best_vgene, best_score, best_threshold, best_margin, scores:{vgene:{score,threshold,human,margin}}}. A chain is "human" to Hu-mAb if ANY V-gene score >= that V-gene's threshold. Heavy or light alone is allowed.
# score_only=False (humanisation): iterative residue substitution -> humanised_heavy, humanised_light, mutations_h, mutations_l. vgene_h/vgene_l force a target V-gene RF model; threshold_h/threshold_l override the humanised-score thresholds. CDR-preserving (framework mutations only), like humatch_humanise.
# In score mode the light-chain family (kappa/lambda) is decided from ANARCI and scored against that family's RF models; the returned family is in `light_family`. Humatch remains the humanness priority; Hu-mAb is the complementary second signal.
# ALWAYS run Humatch first and treat it as the prior over Hu-mAb; ask the user before running Hu-mAb at all.

execute_predict_structure(heavy=None, light=None, output_name=None, antibodies=None) -> dict  # GPU | ~2.9 GB | ~14s
# Single: heavy + light -> pdb_file
# Batch: antibodies=[{name, heavy, light}, ...] -> output_dir with PDBs
# Returns mean_bfactor: mean per-residue RMSPE (Å). Lower = confident. Per-residue >1 Å = likely inaccurate.

execute_run_tap(heavy=None, light=None, ncores=None, antibodies=None) -> dict  # GPU | ~3 GB | ~35s single, ~4s/ab amortized in batch (n=10, ncores=16)
# Single: heavy + light -> tap_results keyed by "Fv1"
# Batch: antibodies=[{name, heavy, light}, ...] -> tap_results keyed by name
# Runs natively (open-sourced 2026-12-01). ABodyBuilder2 modelling uses the GPU, rest is CPU.
# Returns: tap_results with Flags (L, PSH, PPC, PNC, SFvCSP), charge data
# TAP exits 0 when its modelling step fails, leaving the entry null and the
# structural flags uncomputed; the wrapper turns that into success=False with
# partial=True, so a result with flags in it is a result that really ran.
# ncores: defaults to min(cpu_count, 4). In batch mode, ncores parallelizes across antibodies — raise it.

execute_run_antifold(pdb_file: str, num_sequences=10, temperature=0.2, regions="CDR1 CDR2 CDR3", seed=None) -> dict  # GPU | ~1.5 GB | ~12s
# Returns: fasta_file, seed, sequences[{header, sequence, score, global_score, seq_recovery, mutations}] (VH/VL separated by /)
#   and parental{} — the input sequence, which AntiFold writes as FASTA record 0. It is NOT in sequences[].
# Also returns csv_file (per-residue log-likelihoods for all 20 AAs) and position_tolerance
#   {chain: {pdb_posins: perplexity}} — inverse-folding tolerance, higher = more mutable
#   (1.0 = fully determined; framework sits near 1, CDR3 several-fold higher).
# Regions: CDR1 CDR2 CDR3 | CDRH1-3 | CDRL1-3 | FW1-4 | FWH1-4 | FWL1-4 | all allH allL
# Temperature: 0.10-0.15=conservative, 0.20=default, 0.25-0.30=moderate, >0.30=caution
# seed: omit for a fresh seed per call — this is what makes re-running actually over-generate.
#   Pass a returned seed to reproduce that run exactly. (The upstream --seed flag alone does nothing.)

execute_check_liabilities(sequence: str, chain_name: str = "Chain") -> dict  # CPU | 0 MB GPU | ~0s
# Returns: total_liabilities, liabilities[{liability, count, motifs_found[{motif, imgt_positions}], risk}]

execute_suggest_liability_fixes(sequence: str, chain_name: str = "Chain") -> dict  # CPU | 0 MB GPU | ~0s
# Returns: suggestions[{liability, motif, imgt_positions, region, suggested_fixes[{mutation, risk}]}]

execute_mutate_sequence(sequence: str, mutations: str, chain_name: str = "Chain") -> dict  # CPU | 0 MB GPU | ~0s
# mutations format: "D30N, E95Q" (orig_aa + IMGT_pos + new_aa)

execute_ablang_restore(sequence: str, chain_type="heavy", mask_positions=None, device=None) -> dict  # GPU when available | ~655 MB peak | ~2s
# AbLang v1: single-chain, germline-focused. Best for restoring missing/truncated residues.
# Mark missing with '*' or provide mask_positions (1-indexed).
# device: defaults to cuda when a GPU is visible; pass "cpu" to force CPU.

execute_ablang2_score(heavy=None, light=None, mask_positions_heavy=None, mask_positions_light=None) -> dict  # GPU | ~2.6 GB score / ~0.4 GB restore | ~3s
# AbLang2: paired VH/VL, NGL-focused. Better for scoring mutations away from germline.
# Pass heavy, light, or both — a single chain is valid. `chains` in the result is "H", "L" or "HL".
# mask_positions_* are 1-based SEQUENCE positions, not IMGT numbers.
# No masks -> SCORE mode: pseudo_log_likelihood, confidence, and residue_probabilities{heavy,light}
#   with one {position, residue, probability, top_predicted, top_probability} per residue.
#   Both scores are mean-per-token, so they compare across variants of different length.
# With masks -> RESTORE mode: restored_heavy, restored_light, positions_restored_*, and
#   residue_likelihoods{heavy,light} listing ONLY the masked positions, top-5 each.
#   Restore is argmax — one sequence per mask set, not a sample. Vary the mask for diversity.

execute_run_lichen(heavy=None, n=10, germline_seed=None, filtering=None, custom_seed=None, cdrs=None, numbering_scheme="IMGT", heavies=None, cpu=False, ncpu=-1) -> dict  # GPU | ~1.2 GB | per-call (n=10): ~15s unconstrained, ~70s with cdrs, ~3.5min with filtering=['Humatch']
# Generate light chains for a heavy chain.
# heavy: one sequence, or a LIST OF TWO to design a common light for a bispecific (mode="bispecific").
# heavies: batch — [{heavy, name?, germline_seed?, custom_seed?, cdrs?, filtering?}]. Loads the model
#   once instead of per call (load is ~2s, comparable to one unconstrained generation).
# numbering_scheme: "IMGT" (default) or "Kabat" — how `cdrs` are interpreted.
# cpu/ncpu: force CPU and set core count.
# filtering=['Humatch'] gates on the LIGHT CHAIN ALONE (max light V-gene score > 0.95) and never sees
#   the heavy, so it does not raise paired CNN_P. It reloads the Humatch CNN per candidate: measured
#   85s vs 31s unconstrained at n=5. To improve CNN_P, score with humatch_classify and select on it.

execute_lichen_score(pairs: list, cpu=False, ncpu=-1) -> dict  # GPU | ~1.2 GB | fast
# Score existing VH/VL pairs — pairs=[{heavy, light, name?}]. Wraps LICHEN's light_log_likelihood
# and light_perplexity. Returns per pair: log_likelihood (a SUM over the light, so NOT comparable
# across lights of different length) and perplexity (length-normalised, so comparable).
# Measured on 27 pairs, cognate vs cross-paired perplexity was 1.984 vs 1.997 with identical medians
#   — it did NOT separate cognate from cross-paired lights. Do not use it as a cross-pairing test.
# *** LICHEN IS THE DEFAULT LIGHT-CHAIN GENERATOR — it takes priority over p-IgGen. ***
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

execute_run_piggen(heavy=None, light=None, n=10, temperature=1.2, developable=False, top_p=0.95, bottom_n_percent=None, initial_sequence=None, backwards=False, device=None) -> dict  # GPU | ~630 MB | ~14s (22M params — also fine on CPU, pass device="cpu")
# Modes: heavy only → generate light; light only → generate heavy; neither → de novo; both → score
# The SUPPLIED chain is preserved verbatim (it is the prompt); the GENERATED partner chain is de novo, CDRs included.
# developable=True uses the developability-optimized model (finetuned on 909,790 seqs that were green on all four
#   structure-based TAP metrics: PSH, PPC, PNC, SFvCSP). Paper raises temperature to 1.25 for it to keep diversity,
#   and filters CDR length post-generation. developable= applies to scoring mode too.
# temperature/top_p: paper's generation protocol is temp=1.2, top_p=0.95, then discard the bottom 5% by likelihood.
# bottom_n_percent: that likelihood filter. DE NOVO ONLY, and ignored even there unless n >= 100 — upstream's
#   conditional branches never pass it through at all. To actually get it: de novo, n>=100, then trim. Left as None
#   it takes the CLI default (5), inert at our usual n. The wrapper emits a note when you pass it somewhere inert.
# Inputs are rejected (not coerced) if they contain anything outside ACDEFGHIKLMNPQRSTVWYBZ — including lowercase.
#   The tokenizer has no unk token, so an X / * / lowercase residue would otherwise be silently DROPPED and the
#   sequence scored or prompted as if it were never there.
# initial_sequence: seed prefix for de novo generation only (suffix if backwards=True). The wrapper prepends the
#   required start token if you omit it. backwards= also applies to de novo only.
# Scoring mode returns log_likelihood = MEAN PER-TOKEN log-likelihood (special tokens masked), so it is
#   length-normalised and comparable across sequences; perplexity = exp(-log_likelihood) is returned alongside.
# n_generated can be < n: p-IgGen silently discards generations that fail its own start/end-token validation.

execute_run_space2(pdb_files: list, cutoff=1.25, n_jobs=-1, d_metric="rmsd", length_tolerance="same_length_only") -> dict  # CPU | 0 MB GPU | varies
# Cluster antibodies by structural CDR similarity. Requires ≥2 IMGT-numbered PDBs (chain IDs H/L).
# By default compares only within groups of identical CDR lengths (all six), so a CDR edit that
#   changes length puts that candidate in its own cluster — which reads as maximal diversity.
# To compare across lengths, relax length_tolerance (array of one per CDR, H1-3 then L1-3);
#   that, not d_metric, is the deciding knob. rmsd allows at most 1 — beyond that use d_metric="dtw".

execute_run_paragraph(pdb_file: str, heavy_chain="H", light_chain="L") -> dict  # CPU | ~26 MB GPU | ~0.6s
# Predict paratope from structure. Returns binding_residues (probability ≥ 0.734).

execute_run_itsflexible(pdb_file: str, chain="H", resi_start=107, resi_end=116, predictor="loop", ab_chains=None) -> dict  # CPU | 0 MB GPU | ~1-2s
# Classify CDR / loop conformational flexibility from a PDB. Returns flexibility_score 0-1 (higher = more flexible, multi-conformer).
# predictor="loop": similarity over loop residues (default CDR3 bounds 107-116). "anchors": over flanking Fv residues (use 105-118).
# Requires IMGT-numbered PDB. Pass ab_chains (e.g. "HL") for antibodies; defaults to `chain`.
# Each predictor has its own FPR/FNR-calibrated bands (ITsFlexible README, Spoendlin et al. 2025):
#   predictor   | hi-conf rigid | lo-conf rigid | ambiguous   | lo-conf flexible | hi-conf flexible
#   loop        | 0    - 0.02   | 0.02 - 0.03   | 0.03 - 0.06 | 0.06 - 0.12      | 0.12 - 1
#   anchors     | 0    - 0.34   | 0.34 - 0.50   | 0.50 - 0.69 | 0.69 - 0.80      | 0.80 - 1
# Each predictor's score is read against its own row. The wrapper applies the bands and returns
# `interpretation` (band label), `call` ("flexible"/"rigid"/"ambiguous") and `call_confidence`
# ("high"/"low"/None). Read `call`.

execute_run_scalop(sequence: str) -> dict  # CPU | 0 MB GPU | ~0.6s
# Assign canonical forms to CDR loops. Accepts VH or VL or VH/VL joined by '/'.
# Canonical forms are NORTH definitions on IMGT numbering (SCALOP defaults scheme='imgt',
#   definition='north') — the labels like "H1-13-A" only compare against other North assignments.

execute_run_kasearch(sequences: list, chain="Heavy", species="Any", regions=["whole"], length_matched=[False], keep_best_n=10, database=$KASEARCH_DB, local_oas_path=$OAS_UNPAIRED_PATH, n_jobs=None) -> dict  # CPU | 0 MB GPU | 1-4 min on tiny (scales with cores), far longer on small/full
# Search OAS for similar antibodies. regions: ["whole"], ["cdrs"], ["cdr3"]
# n_jobs: parallelises get_meta, which dominates runtime — the scan is ~16s regardless of DB size.
#   Defaults to min(usable cores, 8).
# database/local_oas_path default to $KASEARCH_DB / $OAS_UNPAIRED_PATH, else the OPIG
#   mirrors — get_meta does no network I/O. Missing data returns which var to set.
#   local_oas_path=None is explicit: query the live OAS web service instead.
# DATABASES differ in COVERAGE, not just size — the default holds Human heavy chains ONLY:
#   oasdb_tiny_20230111  248MB  10M   Heavy/Human only  <- DEFAULT
#   oasdb_small_20230111 2.6GB  86M   Heavy: Camel/Human/Humanised/Mouse/Rabbit/Rat/Rhesus + Light
#   oasdb_20230111        63GB  2.4B  same species breadth as small (paper version)
#   On the default DB, species= is inert and chain="Light" trips an assertion — swap the database
#   for a non-human or light-chain search.
```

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
Load the **`ab-opt-validate`** skill. Runs `anarci_number` on both chains.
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
- Always validate sequences with `anarci_number` first.
- Always use tools — never guess results.
- Interpret results for the user — don't just dump tool output.
- Log what you did and why.
