# ABagent - Development Notes

## Project Overview
An antibody optimization agent powered by Claude + bioinformatics tools.
The agent receives antibody sequences and optimizes them for humanness, developability, etc.

## Architecture
- `claude_agent.py` - Main agent: system prompt, tool definitions, tool execution functions, chat loop
- Uses Claude API (model: claude-sonnet-4-20250514) with function calling
- Tools are defined as JSON schemas, executed locally via subprocess/Python

## Available Tools
1. **humatch_classify** - Score humanness (CNN_H, CNN_L, CNN_P scores, 0-1)
2. **humatch_humanise** - Humanize sequences (modifies framework regions)
3. **predict_structure** - ABodyBuilder2 structure prediction (outputs PDB)
4. **run_antifold** - Inverse folding, generate sequence variants from structure
5. **run_tap** - TAP developability assessment (via Singularity container)
6. **check_liabilities** - ANARCI-based liability checking (deamidation, oxidation, etc.)
7. **python_execute** - Sandboxed Python execution for data transformation
8. **memory_store/recall/list/compare** - Store and compare antibody candidates

## Benchmark System

### Level 1 (Pairwise Comparison)
- File: `tests/level1_benchmark.json` (10 test cases)
- Runner: `tests/test_benchmark.py`
- Tests: Given two sequences, which is better for X property?
- Categories: DEV (developability), LIAB (liabilities), HUM (humanness), STR (structure)

### Level 2 (Optimization)
- File: `tests/level2_benchmark.json` (3 cases), `tests/level2_4d5_test.json` (single 4D5 case)
- Runner: `tests/test_benchmark_level2.py`, `tests/test_4d5_optimization.py`
- Tests: Optimize a starting sequence, validate candidates
- Validation: `tests/validate_sequences.py` (ANARCI, HuMatch, TAP, CDR comparison)

### Ablation Configs (`tests/configs/`)
- `baseline.json` - No guidance, agent decides everything
- `workflow_guided.json` - Step-by-step tool ordering guidance
- `planning_mode.json` - Write a plan before executing tools
- `feedback_loop.json` - Critic-driven iteration: evaluate own candidates, identify weaknesses, improve

Usage: `python tests/test_4d5_optimization.py --config workflow_guided`
Output files: `logs/4d5_{config_name}_{timestamp}.json`

## Key Design Decisions

### System Prompt Philosophy
- System prompt has tools + domain knowledge + output format requirements
- System prompt does NOT have a fixed pipeline/workflow - agent has freedom to decide its own approach
- Pipeline/workflow guidance belongs ONLY in ablation configs (like workflow_guided.json)
- Domain rules that always apply go in system prompt, NOT in configs

### Domain Rules (Always Apply - in system prompt)
1. **CDR preservation**: All CDRs should be preserved when possible. CDR-H3 is the MOST IMPORTANT to preserve (critical for antigen binding), but CAN be modified if needed
2. **Report CDR changes**: Always state which CDRs were modified and by how many residues
3. **Tool failures**: Always report failures, never silently skip
4. **Multiple candidates**: For optimization tasks, provide at least 5 prioritized candidates with ranking rationale
5. **AntiFold transparency**: When using AntiFold, explain parameter choices (temperature, num_sequences), report how many generated vs evaluated, state selection criteria

### Output Format Requirements (in system prompt)
- Structured workflow summary table (Step | Tool | Input | Output)
- Each candidate: Name, Source tool, VH, VL, Scores, Changes from original
- End with Summary

## Known Issues & Fixes

### ANARCI "empty numbering" (FIXED)
- **Root cause**: `execute_check_liabilities` was parsing ANARCI return structure incorrectly
- ANARCI returns `(numberings, alignment_details, hit_tables)`
- `numberings[0][0]` = list of domain hits, each is `(domain_numbering, chain_type)`
- Old code treated the domain hit list as the numbering directly, skipping one level
- **Fix**: Added `first_hit = domain_hits[0]` then `numbering_list, chain_type = first_hit`

### Sequence Extraction
- Agent outputs sequences in single backticks `` `SEQUENCE` ``, not triple backticks
- `extract_all_sequences()` in `test_4d5_optimization.py` handles both formats
- Strategies: single backtick VH/VL labeled, triple backtick blocks, inline, fallback

### Agent Behavior Issues Observed
- Agent sometimes modifies CDR-H3 when using AntiFold variants (should warn user)
- Agent silently ignores tool failures (addressed with "report failures" rule)
- AntiFold parameter choices not explained (addressed with transparency rule)
- Agent generated 5 AntiFold variants but only used 2 without explaining selection criteria

## 4D5 Test Case
- Starting: Murine 4D5 (anti-HER2, trastuzumab precursor)
- VH: EVQLQQSGPELVKPGASVKISCKASGYTFTDYTIHWVKQRPGQGLEWIGRIYPTNGYTRYDPKFKDKATLTVDKSSSTVYMELSSLTSEDTAVYYCSRWGGDGFYAMDYWGQGTTLTVSS
- VL: DIQMTQSPSSLSASVGDRVTITCRASQDVNTAVAWYQQKPGKAPKLLIYSASFLESGVPSRFSGSRSGTDFTLTISSLQPEDFATYYCQQHYTTPPTFGQGTKVEIK
- Reference: Trastuzumab (Herceptin)
- Optimize for: humanness, developability
- Baseline results: VH humanness went from 0.123 to 0.974-0.999 across 3 candidates

## User Preferences
- No hardcoded pipelines in agent - freedom to choose workflow
- Configs are for ablation experiments only, not permanent agent behavior
- Always provide diverse candidates (at least 5) with prioritization
- Feedback loop should always try to improve, even when results look good
- Planning mode = just "what tools in what order", not detailed strategy
- CDR-H3 can be modified but is most important to preserve
- Agent should explain its reasoning for tool parameter choices
- Verbose output should show tool inputs and results during test runs
- Log files include config name and timestamp in filename

## File Structure
```
ABagent/
  claude_agent.py          # Main agent
  AGENT_NOTES.md           # This file
  logs/                    # Test output logs
  tests/
    test_benchmark.py      # Level 1 runner
    test_benchmark_level2.py  # Level 2 runner
    test_4d5_optimization.py  # 4D5 test with config support
    validate_sequences.py  # Sequence validation
    level1_benchmark.json  # Level 1 test cases
    level2_benchmark.json  # Level 2 test cases
    level2_4d5_test.json   # Single 4D5 test case
    configs/
      baseline.json
      workflow_guided.json
      planning_mode.json
      feedback_loop.json
```
