"""
Antibody Optimization Test with Ablation Configs

Tests antibody humanization with different agent configurations.
Supports any Level 2 test case JSON (4D5, Omalizumab, etc.)
Configs: baseline, workflow_guided, planning_mode, feedback_loop
"""

import sys
import json
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from claude_agent import create_agent, chat
from validate_sequences import validate_sequence_pair, print_validation_summary, save_validation_results

# Directories
OUTPUTS_DIR = Path(__file__).parent.parent / "outputs"
OUTPUTS_DIR.mkdir(exist_ok=True)
CONFIGS_DIR = Path(__file__).parent / "configs"


def load_config(config_name: str = "baseline") -> dict:
    """Load an ablation config by name."""
    config_path = CONFIGS_DIR / f"{config_name}.json"
    if not config_path.exists():
        print(f"Config '{config_name}' not found, using baseline")
        config_path = CONFIGS_DIR / "baseline.json"

    with open(config_path) as f:
        return json.load(f)


def list_configs() -> list:
    """List available config names."""
    return [p.stem for p in CONFIGS_DIR.glob("*.json")]


def load_test_case(json_path: str = None):
    """Load the 4D5 test case."""
    if json_path is None:
        json_path = Path(__file__).parent / "level2_4d5_test.json"

    with open(json_path) as f:
        data = json.load(f)

    return data["test_cases"][0]


def extract_all_sequences(response: str) -> list:
    """Extract all VH/VL pairs from response (handles multiple candidates)."""
    import re

    candidates = []

    # Strategy 1: Find sequences in single backticks after VH/VL labels
    # Pattern: **VH:** `SEQUENCE` or VH: `SEQUENCE`
    vh_backtick = re.findall(r'\*?\*?VH\*?\*?[^`]*`([A-Z]{80,})`', response, re.IGNORECASE)
    vl_backtick = re.findall(r'\*?\*?VL\*?\*?[^`]*`([A-Z]{80,})`', response, re.IGNORECASE)

    # Strategy 2: Find sequences in triple backticks (code blocks)
    vh_blocks = re.findall(r'(?:VH|Heavy)[^`]*```(?:\w*)\s*\n?([A-Z]{80,})\s*\n?```', response, re.IGNORECASE)
    vl_blocks = re.findall(r'(?:VL|Light)[^`]*```(?:\w*)\s*\n?([A-Z]{80,})\s*\n?```', response, re.IGNORECASE)

    # Strategy 3: Find inline sequences (VH: SEQUENCE)
    vh_inline = re.findall(r'VH[^:]*:\s*([A-Z]{80,})', response, re.IGNORECASE)
    vl_inline = re.findall(r'VL[^:]*:\s*([A-Z]{80,})', response, re.IGNORECASE)

    # Combine all found sequences (prioritize backtick format)
    vh_seqs = vh_backtick + vh_blocks + vh_inline
    vl_seqs = vl_backtick + vl_blocks + vl_inline

    # Strategy 4: Find all sequences in backticks as fallback
    all_backtick_seqs = re.findall(r'`([A-Z]{80,})`', response)
    all_code_blocks = re.findall(r'```(?:\w*)\s*\n?([A-Z]{80,})\s*\n?```', response, re.IGNORECASE)

    # If we have matching counts from labeled patterns, pair them
    if len(vh_seqs) == len(vl_seqs) and len(vh_seqs) > 0:
        for vh, vl in zip(vh_seqs, vl_seqs):
            candidates.append({"VH": vh.upper().strip(), "VL": vl.upper().strip()})
    # Fallback: pair all backtick sequences (assume VH, VL, VH, VL order)
    elif len(all_backtick_seqs) >= 2:
        for i in range(0, len(all_backtick_seqs) - 1, 2):
            candidates.append({
                "VH": all_backtick_seqs[i].upper().strip(),
                "VL": all_backtick_seqs[i+1].upper().strip()
            })
    # Fallback: code blocks
    elif len(all_code_blocks) >= 2:
        for i in range(0, len(all_code_blocks) - 1, 2):
            candidates.append({
                "VH": all_code_blocks[i].upper().strip(),
                "VL": all_code_blocks[i+1].upper().strip()
            })

    # Deduplicate
    seen = set()
    unique_candidates = []
    for c in candidates:
        key = (c["VH"], c["VL"])
        if key not in seen:
            seen.add(key)
            unique_candidates.append(c)

    return unique_candidates


def build_prompt(case: dict, config: dict = None) -> str:
    """Build the optimization prompt with optional config additions."""
    start = case["starting_sequence"]
    optimize_goals = ", ".join(case["optimize"])
    constraints_text = "\n".join(f"- {c}" for c in case["constraints"])

    prompt = f"""Optimize the following antibody sequence for: {optimize_goals}

Starting Sequence ({start['name']}):
VH: {start['VH']}
VL: {start['VL']}

Constraints:
{constraints_text}

"""

    # Append config-specific prompt additions
    if config and config.get("prompt_additions"):
        prompt += config["prompt_additions"]

    return prompt


def serialize_block(block):
    """Serialize a single content block (Anthropic API object or dict)."""
    if isinstance(block, dict):
        return block
    if hasattr(block, 'model_dump'):
        # Pydantic model (Anthropic SDK v0.18+)
        return block.model_dump()
    if hasattr(block, 'dict'):
        # Pydantic model (older SDK)
        return block.dict()
    if hasattr(block, 'type'):
        # Manual extraction for ContentBlock objects
        block_dict = {"type": block.type}
        for attr in ['text', 'name', 'input', 'id', 'tool_use_id', 'content']:
            if hasattr(block, attr):
                val = getattr(block, attr)
                if val is not None:
                    block_dict[attr] = val
        return block_dict
    return str(block)


def serialize_conversation(conv):
    """Convert conversation to JSON-serializable format. Captures everything."""
    serialized = []
    for msg in conv:
        if isinstance(msg, dict):
            serialized_msg = {"role": msg.get("role", "unknown")}
            content = msg.get("content", "")
            if isinstance(content, str):
                serialized_msg["content"] = content
            elif isinstance(content, list):
                serialized_msg["content"] = [serialize_block(block) for block in content]
            else:
                serialized_msg["content"] = serialize_block(content)
            serialized.append(serialized_msg)
        else:
            serialized.append(str(msg))
    return serialized


def run_optimization_test(json_path: str = None, config_name: str = "baseline", verbose: bool = True):
    """Run an antibody optimization test with specified config."""
    # Load config
    config = load_config(config_name)

    # Load test case first to get name for output dir
    case = load_test_case(json_path)
    case_name = case['case_id'].lower().replace(' ', '_')

    # Create run-specific output directory
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    run_dir = OUTPUTS_DIR / f"{case_name}_{config_name}_{timestamp}"
    run_dir.mkdir(exist_ok=True)

    # Create streaming log file (JSONL format - one event per line)
    stream_log_path = run_dir / "events.jsonl"

    def log_event(event_type: str, data: dict):
        """Append an event to the streaming log."""
        event = {"timestamp": datetime.now().isoformat(), "event": event_type, **data}
        with open(stream_log_path, 'a') as f:
            f.write(json.dumps(event) + "\n")

    print("=" * 70)
    print(f"OPTIMIZATION TEST: {case['case_id']} ({config['name']})")
    print("=" * 70)
    print(f"Config: {config['name']} - {config['description']}")
    print(f"Output directory: {run_dir}")

    print(f"\nCase: {case['case_id']}")
    print(f"Starting: {case['starting_sequence']['name']}")
    if case.get('reference_sequence'):
        print(f"Reference: {case['reference_sequence']['name']}")
    print(f"Optimize: {', '.join(case['optimize'])}")

    # Log test start
    log_start = {
        "config": config["name"],
        "case_id": case["case_id"],
        "starting_sequence": case["starting_sequence"],
        "optimize": case["optimize"]
    }
    if case.get("reference_sequence"):
        log_start["reference_sequence"] = case["reference_sequence"]
    log_event("test_start", log_start)

    # Build prompt with config additions
    prompt = build_prompt(case, config)
    log_event("prompt_built", {"prompt": prompt})

    print("\n" + "-" * 70)
    print("PROMPT TO AGENT:")
    print("-" * 70)
    print(prompt)
    print("-" * 70)

    # Run agent
    print("\n[Sending to agent...]\n")

    client = create_agent()
    conversation = []

    try:
        result = chat(client, conversation, prompt, verbose=verbose, on_event=log_event)
        response = result["response"]
        tools_used = result["tools_used"]
        full_conversation = conversation
    except Exception as e:
        log_event("error", {"error": str(e)})
        print(f"ERROR: {e}")
        return None

    # Print tools used
    if tools_used:
        tool_names = [t["name"] for t in tools_used]
        print(f"Tools Used: {', '.join(set(tool_names))}")
        for t in tools_used:
            print(f"  -> {t['name']}")
        print()

    # Print response
    print("AGENT RESPONSE:")
    print("-" * 70)
    print(response)
    print("-" * 70)

    # Extract sequences
    print("\n--- EXTRACTING SEQUENCES ---")
    candidates = extract_all_sequences(response)
    log_event("candidates_extracted", {"count": len(candidates), "candidates": candidates})
    print(f"Found {len(candidates)} candidate(s)")

    for i, c in enumerate(candidates):
        print(f"\nCandidate {i+1}:")
        print(f"  VH: {c['VH'][:50]}... ({len(c['VH'])} aa)")
        print(f"  VL: {c['VL'][:50]}... ({len(c['VL'])} aa)")

    # Validate each candidate
    print("\n--- VALIDATING CANDIDATES ---")
    original_vh = case["starting_sequence"]["VH"]
    original_vl = case["starting_sequence"]["VL"]

    validations = []
    for i, candidate in enumerate(candidates):
        print(f"\nValidating candidate {i+1}...")
        validation = validate_sequence_pair(
            candidate["VH"],
            candidate["VL"],
            original_vh,
            original_vl
        )
        validation["candidate_index"] = i
        validation["vh_sequence"] = candidate["VH"]
        validation["vl_sequence"] = candidate["VL"]
        validations.append(validation)
        log_event("validation_complete", {"candidate_index": i, "validation": validation})
        print_validation_summary(validation)

    # Build final summary results
    results = {
        "case_id": case["case_id"],
        "config_name": config["name"],
        "config_settings": config["settings"],
        "timestamp": datetime.now().isoformat(),
        "starting_sequence": case["starting_sequence"],
        "reference_sequence": case.get("reference_sequence"),
        "agent_interaction": {
            "prompt": prompt,
            "final_response": response,
            "tools_used": tools_used,
            "full_conversation": serialize_conversation(full_conversation)
        },
        "candidates_extracted": len(candidates),
        "candidates": candidates,
        "validations": validations
    }

    log_event("test_complete", {"candidates_count": len(candidates), "validations_count": len(validations)})

    # Save final summary JSON
    summary_path = run_dir / "summary.json"
    with open(summary_path, 'w') as f:
        json.dump(results, f, indent=2)

    # Save validation results
    validation_path = run_dir / "validations.json"
    with open(validation_path, 'w') as f:
        json.dump({"validations": validations}, f, indent=2)

    print(f"\n\nOutput directory: {run_dir}")
    print(f"  - events.jsonl (streaming log)")
    print(f"  - summary.json (full results)")
    print(f"  - validations.json (validation details)")
    print("=" * 70)

    return results


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run antibody optimization test")
    parser.add_argument("--json", "-j", type=str, help="Path to test case JSON (default: level2_4d5_test.json)")
    parser.add_argument("--config", "-c", type=str, default="baseline",
                        help="Config name: baseline, workflow_guided, planning_mode, feedback_loop")
    parser.add_argument("--list-configs", action="store_true", help="List available configs")
    parser.add_argument("--quiet", "-q", action="store_true", help="Less verbose output")

    args = parser.parse_args()

    if args.list_configs:
        print("Available configs:")
        for name in list_configs():
            config = load_config(name)
            print(f"  {name}: {config['description']}")
    else:
        run_optimization_test(json_path=args.json, config_name=args.config, verbose=not args.quiet)
