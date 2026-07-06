# ABagent — Minimal Reference (Ablation: Tool Signatures Only)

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

execute_run_antifold(pdb_file: str, num_sequences=10, temperature=0.2, regions="CDR1 CDR2 CDR3") -> dict
# Returns: fasta_file, sequences[{header, sequence}] (VH/VL separated by /)
# Regions: CDR1 CDR2 CDR3 | CDRH1-3 | CDRL1-3 | FW1-4 | FWH1-4 | FWL1-4 | all allH allL

execute_check_liabilities(sequence: str, chain_name: str = "Chain") -> dict
# Returns: total_liabilities, liabilities[{liability, count, motifs_found[{motif, imgt_positions}], risk}]

execute_suggest_liability_fixes(sequence: str, chain_name: str = "Chain") -> dict
# Returns: suggestions[{liability, motif, imgt_positions, region, suggested_fixes[{mutation, risk}]}]

execute_mutate_sequence(sequence: str, mutations: str, chain_name: str = "Chain") -> dict
# mutations format: "D30N, E95Q" (orig_aa + IMGT_pos + new_aa)
# Returns: mutated_sequence, mutations_applied, mutations_failed

execute_ablang_restore(sequence: str, chain_type: str = "heavy", mask_positions: list = None) -> dict
# AbLang v1: single-chain, germline-focused. Restores missing residues.
# Returns: restored_sequence, positions_restored, residue_likelihoods

execute_ablang2_score(heavy: str, light: str, mask_positions_heavy=None, mask_positions_light=None) -> dict
# AbLang2: paired VH/VL. Scores mutations in paired context.
# Returns: restored_heavy, restored_light, residue_likelihoods per chain

execute_run_lichen(heavy: str, n=10, germline_seed=None, filtering=None, custom_seed=None, cdrs=None) -> dict
# Generate light chain sequences for a given heavy chain.
# Returns: sequences (list of VL strings), n_generated

execute_run_piggen(heavy=None, light=None, n=10, temperature=1.2, developable=False) -> dict
# p-IgGen: generative paired antibody language model.
# Returns: sequences[{heavy, light}], mode, output_dir

execute_run_space2(pdb_files: list, cutoff=1.25, n_jobs=-1) -> dict
# Cluster antibodies by structural CDR similarity.
# Returns: clusters, n_clusters, output_file

execute_run_paragraph(pdb_file: str, heavy_chain="H", light_chain="L") -> dict
# Predict paratope (binding residues) from antibody structure.
# Returns: binding_residues[{chain_type, imgt_position, amino_acid, probability}]

execute_run_scalop(sequence: str) -> dict
# Assign canonical forms to CDR loops from sequence.
# Returns: canonical_forms, assignments

execute_run_kasearch(sequences: list, chain="Heavy", species="Any", regions=["whole"], length_matched=[False], keep_best_n=10, database="oasdb-tiny") -> dict
# Search OAS database for similar known antibody sequences.
# Returns: results (top hits per query with identity scores)
```

## Workflow

1. Validate
2. Humanize
3. Assess developability
4. Fix issues
5. Output results

## Output Format

Save results CSV: `results_<case_name>_<timestamp>.csv`

| Column | Description |
|--------|-------------|
| name | Candidate name |
| VH, VL | Full amino acid sequences |
| source | Which tool produced this candidate |
| CNN_H, CNN_L, CNN_P | Humanness scores |
| TAP_L, TAP_PSH, TAP_PPC, TAP_PNC, TAP_SFvCSP | TAP flag values |
| liabilities_H, liabilities_L | Number of liabilities per chain |
| mutations_from_original | Number of mutations vs starting sequence |
| binding_risk | Estimated binding risk if CDRs were modified |

- Include the original starting sequence as the first row
- Rank candidates best-first (row 2 = top pick, row 3 = second best, etc.)
- Provide at least 5 diverse candidates, ranked with rationale
- Print a brief text summary highlighting the top 2-3 candidates and why
- Always use tools to perform analysis. Never fabricate or estimate results.
