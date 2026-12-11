# AbI Tool Signatures

Every tool in `claude_agent.py`, with its signature, returns, GPU/runtime
cost and usage notes. Read this before the first tool call of a task — the
call convention and the Core Principles are in `abi_reference.md`.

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
# WHICH TO USE: anarcii_number is THE DEFAULT and the numbering authority — it numbers what
# v1 rejects, and on a disagreement it decides. Run anarci_number ALONGSIDE it, for the two
# fields ANARCII does not return: species and germlines. Cost: v1 ~0.7s, ANARCII ~14s per
# chain, so a pair is about half a minute. On a conventional pair the CDRs come out identical;
# ANARCII earns its time on single-domain, truncated and engineered input, and on
# sequence_quality, which v1 leaves null on inputs it numbers without comment.
# v1 alone is right only when speed matters and the input is known-conventional.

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
