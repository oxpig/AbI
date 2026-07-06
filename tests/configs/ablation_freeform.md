# ABagent Quick Reference
# Read this instead of claude_agent.py — has everything needed to run optimizations.

## Environment Setup

**Project directory:** `/scratch/fast/ziv/ABagent/`
The Python environment has installed: Humatch, ANARCI, ImmuneBuilder, AntiFold, AbLang, AbLang2, LICHEN, p-IgGen, SPACE2, Paragraph, SCALOP, KA-Search, pandas, numpy.
TAP runs via singularity at `/ceph/opig-shared/datasets/SAbBox/singularity/sabbox.sif`.

## Output Directory — DO THIS FIRST

**Before running any tools**, create a run directory and cd into it:
```bash
RUN_DIR=/scratch/fast/ziv/ABagent/outputs/claude_code/<case_name>_$(date +%Y-%m-%d_%H%M)
mkdir -p $RUN_DIR && cd $RUN_DIR
```
All tool outputs (PDBs, TAP dirs, AntiFold FASTAs, CSVs, reports) land here automatically.
Tell the user the path at the start.

## How to Call Tools

All tools are Python functions in `claude_agent.py`. Since we cd into the run dir,
add the project root to the Python path:
```bash
cd $RUN_DIR && PYTHONPATH=/scratch/fast/ziv/ABagent python -c "from claude_agent import ..."
```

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

execute_run_tap(heavy: str, light: str) -> dict
# Returns: tap_results with Flags (L, PSH, PPC, PNC, SFvCSP), charge data
# Uses singularity image at /ceph/opig-shared/datasets/SAbBox/singularity/sabbox.sif

execute_run_antifold(pdb_file: str, num_sequences=10, temperature=0.2, regions="CDR1 CDR2 CDR3") -> dict
# Returns: fasta_file, sequences[{header, sequence}] (VH/VL separated by /)
# Regions: CDR1 CDR2 CDR3 | CDRH1-3 | CDRL1-3 | FW1-4 | FWH1-4 | FWL1-4 | all allH allL
# Temperature: 0.10-0.15=conservative, 0.20=default, 0.25-0.30=moderate diversity, >0.30=caution
# Additional flags: --limit_variation, --antigen_chain, --exclude_heavy, --exclude_light

execute_check_liabilities(sequence: str, chain_name: str = "Chain") -> dict
# Returns: total_liabilities, liabilities[{liability, count, motifs_found[{motif, imgt_positions}], risk}]

execute_suggest_liability_fixes(sequence: str, chain_name: str = "Chain") -> dict
# Returns: suggestions[{liability, motif, imgt_positions, region, suggested_fixes[{mutation, risk}]}]

execute_mutate_sequence(sequence: str, mutations: str, chain_name: str = "Chain") -> dict
# mutations format: "D30N, E95Q" (orig_aa + IMGT_pos + new_aa)
# Returns: mutated_sequence, mutations_applied, mutations_failed

# --- Sequence Language Models ---

execute_ablang_restore(sequence: str, chain_type: str = "heavy", mask_positions: list = None) -> dict
# AbLang v1: single-chain, germline-focused. Best for restoring missing/truncated residues.
# Mark missing residues with '*' or provide mask_positions (1-indexed) to replace.
# chain_type: "heavy" or "light" (processes one chain at a time)
# Returns: restored_sequence, positions_restored, residue_likelihoods[{position, restored_to, top_predictions}]

execute_ablang2_score(heavy: str, light: str, mask_positions_heavy=None, mask_positions_light=None) -> dict
# AbLang2: paired VH/VL, NGL-focused. Better for scoring mutations away from germline.
# Processes both chains together — understands VH/VL interactions.
# Returns: restored_heavy, restored_light, residue_likelihoods per chain

# --- Sequence Generation ---

execute_run_lichen(heavy: str, n=10, germline_seed=None, filtering=None, custom_seed=None, cdrs=None) -> dict
# Generate light chain sequences for a given heavy chain.
# germline_seed: e.g. ["IGKV1"] to constrain V-gene family
# filtering: ["redundancy", "diversity", "ANARCII", "Humatch", "AbLang2"]
# cdrs: [CDRL1, CDRL2, CDRL3] — use None for positions to generate freely
# Returns: sequences (list of VL strings), n_generated

execute_run_piggen(heavy=None, light=None, n=10, temperature=1.2, developable=False) -> dict
# p-IgGen: generative paired antibody language model.
# Modes: heavy only → generate light; light only → generate heavy; neither → de novo; both → score likelihood
# developable=True uses developability-optimized model
# Returns: sequences[{heavy, light}], mode, output_dir

# --- Structure Analysis ---

execute_run_space2(pdb_files: list, cutoff=1.25, n_jobs=-1) -> dict
# Cluster antibodies by structural CDR similarity. Requires ≥2 IMGT-numbered PDB files.
# PDBs must have chain IDs H/L (ImmuneBuilder output works directly).
# Returns: clusters[{id, cluster_by_length, cluster_by_rmsd}], n_clusters, output_file

execute_run_paragraph(pdb_file: str, heavy_chain="H", light_chain="L") -> dict
# Predict paratope (binding residues) from antibody structure.
# PDB must be IMGT-numbered (ImmuneBuilder output works).
# Returns: binding_residues[{chain_type, imgt_position, amino_acid, probability}] (threshold 0.734)
# Also: all_residues with full per-residue probabilities

# --- Sequence Analysis ---

execute_run_scalop(sequence: str) -> dict
# Assign canonical forms to CDR loops from sequence. Accepts VH or VL sequence, or VH/VL joined by '/'.
# Returns: canonical_forms (dict: CDR name → form label, e.g. "H1-13-A"), assignments with template PDBs

execute_run_kasearch(sequences: list, chain="Heavy", species="Any", regions=["whole"], length_matched=[False], keep_best_n=10, database="oasdb-tiny") -> dict
# Search OAS database for similar known antibody sequences.
# regions: ["whole"], ["cdrs"], ["cdr3"], or custom IMGT positions
# Returns: results (top hits per query with identity scores)
```

## What Each Tool Is For

- `anarci_number` — validate sequence, identify chain type/species/CDRs/germlines
- `humatch_classify` — score humanness (CNN_H, CNN_L, CNN_P; 0-1 scale)
- `humatch_humanise` — modify framework regions to increase humanness while preserving CDRs
- `predict_structure` — build IMGT-numbered PDB model from VH/VL sequences
- `run_tap` — compute 5 biophysical developability flags (green/amber/red)
- `run_antifold` — generate sequence variants conditioned on structure for specified regions
- `check_liabilities` — find sequence liability motifs (deamidation, oxidation, glycosylation, etc.)
- `suggest_liability_fixes` — propose safe mutations for each liability
- `mutate_sequence` — apply mutations by IMGT position
- `ablang_restore` — restore missing residues (single-chain, germline-biased)
- `ablang2_score` — score mutations in paired VH/VL context
- `run_lichen` — generate light chains conditioned on heavy chain
- `run_piggen` — generate paired antibody sequences
- `run_space2` — cluster antibodies by structural CDR similarity
- `run_paragraph` — predict paratope (binding) residues from structure
- `run_scalop` — assign CDR canonical structural forms from sequence
- `run_kasearch` — search OAS for similar known sequences

## AbLang vs AbLang2 — When to Use Which

| Feature | AbLang | AbLang2 |
|---------|--------|---------|
| Input | Single chain (heavy OR light) | Paired (heavy AND light together) |
| Focus | Germline-biased | Non-germline (NGL) focused |
| Best for | Restoring missing/truncated residues to germline-like | Scoring mutations, suggesting changes that preserve binding |
| Use when | Sequence is incomplete (missing start/end) | Evaluating candidate mutations, comparing variants |

- **AbLang** predicts what the germline would have → good for filling gaps
- **AbLang2** predicts what functional antibodies have → good for evaluating whether mutations are reasonable in paired context

## CDR Rules (IMGT Numbering)
- CDR1: 27-38, CDR2: 56-65, CDR3: 105-117
- Verniers: 4, 27-36, 41, 42, 52, 53, 55, 84, 94, 118
- CDR-H3 is the most critical for antigen binding — modifying it carries the highest risk but is allowed when necessary
- Always report which CDRs changed, by how many residues, and why

## Liabilities
| Liability | Pattern | Region | Risk | Safe Fix |
|-----------|---------|--------|------|----------|
| N-linked glycosylation | NxS/T (x!=P) | Full Fv | Heterogeneous glycoforms | N→Q |
| Met oxidation | M | CDRs/Verniers | Loss of binding | M→L |
| Trp oxidation | W | CDRs/Verniers | Aggregation risk | W→Y or W→F (moderate risk) |
| Asn deamidation | NG/NS/NT | CDRs/Verniers | Charge variants | N→Q or G/S/T→A |
| Asp isomerization | DG/DS/DT/DD/DH | CDRs/Verniers | Structure changes | D→E or G/S/T→A |
| Lysine glycation | KE/KD/EK/ED | CDRs/Verniers | Heterogeneity | Context-dependent |
| N-terminal Glu | E at pos 1 | N-terminus | Pyroglutamate formation | E→Q |
| Integrin binding | RGD/RYD/LDV | Full Fv | Off-target binding | Break motif (G→A, Y→F, D→E) |
| CD11c/CD18 binding | GPR | Full Fv | Off-target binding | P→A |
| Fragmentation | DP | CDRs/Verniers | Cleavage risk | D→E |

Liability count interpretation: 0 = ideal, 1-3 = acceptable, 4+ = consider optimization.

## Output Format
Save results CSV: `results_<case_name>_<timestamp>.csv`

### CSV Columns
| Column | Description |
|--------|-------------|
| name | Candidate name (e.g., "Humanized_v1", "AntiFold_CDR_v3") |
| VH, VL | Full amino acid sequences |
| source | Which tool produced this candidate |
| CNN_H, CNN_L, CNN_P | Humanness scores from humatch_classify |
| TAP_L, TAP_PSH, TAP_PPC, TAP_PNC, TAP_SFvCSP | TAP flag values (green/amber/red) |
| liabilities_H, liabilities_L | Number of liabilities per chain |
| mutations_from_original | Number of mutations vs starting sequence |
| binding_risk | Estimated binding risk from Paragraph/SCALOP (if CDRs were modified) |

### Instructions
- Include ALL candidates evaluated (not just the best)
- Include the original starting sequence as the first row
- Rank candidates best-first (row 2 = top pick, row 3 = second best, etc.)
- Always include candidates that preserve all CDRs exactly (framework-only changes)
- Print a brief text summary highlighting the top 2-3 candidates and why
- Save `optimization_log.txt` — numbered list of every action, result, and user interaction. Append after each step.

## Behavioral Rules
- Always use tools to perform analysis. Never fabricate or estimate results.
- Report all tool failures with the error message. Never silently skip a failed tool.
- Provide at least 5 diverse candidates for optimization tasks, ranked with rationale.
- Report CDR changes: which CDRs, how many residues, whether changes are justified.
- Justify every selection: when choosing variants, state the criteria.
- Every response must end with: **Summary:** [2-3 sentence summary of what was done].

## File Handling
- When any tool returns a file path, read that file for complete results — tool responses may be truncated.
- When `run_antifold` returns, score ALL variants with `humatch_classify` before selecting which to continue with.
- Use sequences exactly from tools. If you make ANY changes, report what changed and why.

## Workflow Lessons
- Apply mutations ONE AT A TIME and re-score after each — batch mutations make it impossible to identify which change caused problems
- Pre-screen AntiFold variants with simple checks (charge counting, motif scanning) before expensive tools (TAP, humatch)
- TAP results may be nested under "Fv1" key — handle both formats when parsing
- TAP uses internal structure prediction with stochasticity — borderline flags (especially amber) can flip between runs. If a flag comes back amber, re-run TAP 2-3 times and take the **worst** result to be conservative.
- FASTA sequences span multiple lines — concatenate all lines after the header. If sequence contains `/`, split into VH/VL: `heavy, light = sequence.split('/', 1)`
