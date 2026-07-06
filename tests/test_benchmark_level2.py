"""
Antibody Agent Level 2 Benchmark Tests
Optimization tasks with ground truth reference sequences

Each test gives the agent a starting sequence and asks to optimize it.
Evaluation compares the agent's output to the reference sequence.
"""

import sys
import json
import re
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from claude_agent import create_agent, chat, execute_humatch_classify, execute_run_tap

# Logs directory
LOGS_DIR = Path(__file__).parent.parent / "logs"


def save_benchmark_log(results: list, log_path: str = None, level: str = "level2") -> str:
    """Save benchmark results to a JSON log file."""
    LOGS_DIR.mkdir(exist_ok=True)

    if log_path is None:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        log_path = LOGS_DIR / f"{level}_benchmark_{timestamp}.json"
    else:
        log_path = Path(log_path)

    log_data = {
        "level": level,
        "timestamp": datetime.now().isoformat(),
        "total_cases": len(results),
        "exact_matches": sum(1 for r in results if r.get("exact_match")),
        "results": results
    }

    with open(log_path, 'w') as f:
        json.dump(log_data, f, indent=2)

    return str(log_path)


def load_benchmark_cases(json_path: str = None) -> list:
    """Load benchmark test cases from JSON file."""
    if json_path is None:
        json_path = Path(__file__).parent / "level2_benchmark.json"
    with open(json_path, 'r') as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    return data.get('test_cases', [])


def calculate_sequence_similarity(seq1: str, seq2: str) -> dict:
    """Calculate sequence similarity between two sequences."""
    if len(seq1) != len(seq2):
        # Handle different lengths
        min_len = min(len(seq1), len(seq2))
        max_len = max(len(seq1), len(seq2))
        matches = sum(1 for a, b in zip(seq1[:min_len], seq2[:min_len]) if a == b)
        identity = round(100 * matches / max_len, 2)
        return {
            "identical": False,
            "length_match": False,
            "seq1_length": len(seq1),
            "seq2_length": len(seq2),
            "matches": matches,
            "identity_percent": identity
        }
    else:
        matches = sum(1 for a, b in zip(seq1, seq2) if a == b)
        identity = round(100 * matches / len(seq1), 2) if len(seq1) > 0 else 0
        return {
            "identical": seq1 == seq2,
            "length_match": True,
            "length": len(seq1),
            "matches": matches,
            "mismatches": len(seq1) - matches,
            "identity_percent": identity
        }


def extract_sequences(response: str) -> dict:
    """Extract VH and VL sequences from agent response."""
    vh = None
    vl = None

    # Find all code blocks with sequences (letters only, 50+ chars)
    # Pattern: ``` followed by optional language, newline, sequence, newline, ```
    code_blocks = re.findall(r'```(?:\w*)\s*\n([A-Z]{50,})\s*\n```', response, re.IGNORECASE)

    # Also find inline sequences after VH/VL labels
    # Pattern: VH: SEQUENCE (on same line or next line)
    vh_inline = re.search(r'[-*]*\s*VH[^:]*:\s*([A-Z]{50,})', response, re.IGNORECASE)
    vl_inline = re.search(r'[-*]*\s*VL[^:]*:\s*([A-Z]{50,})', response, re.IGNORECASE)

    # Strategy 1: Look for labeled sections with code blocks
    # Split response by VH/VL markers and find sequences in each section
    vh_section_match = re.search(r'(\*\*VH|\bVH\b|Heavy)[^A-Z]*```(?:\w*)\s*\n([A-Z]{50,})\s*\n```', response, re.IGNORECASE)
    vl_section_match = re.search(r'(\*\*VL|\bVL\b|Light)[^A-Z]*```(?:\w*)\s*\n([A-Z]{50,})\s*\n```', response, re.IGNORECASE)

    if vh_section_match:
        vh = vh_section_match.group(2).upper().strip()
    if vl_section_match:
        vl = vl_section_match.group(2).upper().strip()

    # Strategy 2: Use inline matches
    if not vh and vh_inline:
        vh = vh_inline.group(1).upper().strip()
    if not vl and vl_inline:
        vl = vl_inline.group(1).upper().strip()

    # Strategy 3: If we have exactly 2 code blocks and no matches yet, assume first=VH, second=VL
    if (not vh or not vl) and len(code_blocks) >= 2:
        # Check if these look like VH/VL by typical lengths (VH ~120, VL ~107)
        seqs = [s.upper().strip() for s in code_blocks if len(s) > 50]
        if len(seqs) >= 2:
            if not vh:
                vh = seqs[0]
            if not vl:
                vl = seqs[1]

    # Debug: print what we found
    if vh:
        print(f"  [Extracted VH: {len(vh)} residues]")
    if vl:
        print(f"  [Extracted VL: {len(vl)} residues]")

    return {"VH": vh, "VL": vl}


def evaluate_properties(vh: str, vl: str, label: str = "") -> dict:
    """Evaluate humanness and developability properties of a sequence pair."""
    properties = {}

    # Run HuMatch for humanness
    print(f"  Evaluating {label} humanness...")
    humatch_result = execute_humatch_classify(heavy=vh, light=vl)
    if humatch_result.get("success"):
        properties["humanness"] = {
            "cnn_h": humatch_result.get("cnn_h"),
            "cnn_l": humatch_result.get("cnn_l"),
            "cnn_p": humatch_result.get("cnn_p")
        }
    else:
        properties["humanness"] = {"error": humatch_result.get("error", "Failed")}

    # Run TAP for developability
    print(f"  Evaluating {label} developability...")
    tap_result = execute_run_tap(heavy=vh, light=vl)
    if tap_result.get("success"):
        properties["developability"] = tap_result.get("tap_results", {})
        properties["developability"]["output_dir"] = tap_result.get("output_dir")
    else:
        properties["developability"] = {"error": tap_result.get("error", "Failed")}

    return properties


def build_prompt(case: dict) -> str:
    """Build optimization prompt for agent."""
    start = case["starting_sequence"]
    optimize_goals = ", ".join(case["optimize"])
    constraints_text = "\n".join(f"- {c}" for c in case["constraints"])

    prompt = f"""Optimize the following antibody sequence for: {optimize_goals}

Starting Sequence ({start['name']}):
VH: {start['VH']}
VL: {start['VL']}

Constraints:
{constraints_text}

Provide your optimized VH and VL sequences."""

    return prompt


def run_benchmark(case_ids: list = None, interactive: bool = True, json_path: str = None, log_path: str = None, level: str = "level2"):
    """Run Level 2 benchmark tests."""
    print("=" * 70)
    print("ANTIBODY AGENT LEVEL 2 BENCHMARK")
    print("Optimization Tasks")
    print("=" * 70)
    print()

    # Load cases from JSON
    all_cases = load_benchmark_cases(json_path)

    # Filter cases if specific IDs provided
    cases = all_cases
    if case_ids:
        cases = [c for c in all_cases if c["case_id"] in case_ids]

    print(f"Running {len(cases)} test cases...\n")

    client = create_agent()
    results = []

    for i, case in enumerate(cases, 1):
        print("=" * 70)
        print(f"TEST {i}/{len(cases)}: {case['case_id']}")
        print(f"Starting: {case['starting_sequence']['name']}")
        print(f"Reference: {case['reference_sequence']['name']}")
        print(f"Optimize: {', '.join(case['optimize'])}")
        print("=" * 70)

        # Build prompt
        prompt = build_prompt(case)

        print("\nPROMPT TO AGENT:")
        print("-" * 70)
        print(prompt)
        print("-" * 70)
        print("\n[Sending to agent...]\n")

        # Get agent response
        conversation = []
        try:
            result = chat(client, conversation, prompt, verbose=False)
            response = result["response"]
            tools_used = result["tools_used"]  # Full tool info with inputs
            full_conversation = conversation  # Complete interaction history
        except Exception as e:
            response = f"ERROR: {str(e)}"
            tools_used = []
            full_conversation = []

        # Print tools used with their inputs
        if tools_used:
            tool_names = [t["name"] for t in tools_used]
            print(f"Tools Used: {', '.join(set(tool_names))}")
            # Show brief tool details
            for t in tools_used:
                tool_input = t.get("input", {})
                if t["name"] == "humatch_classify":
                    h = tool_input.get("heavy", "")[:20] + "..." if tool_input.get("heavy") else "N/A"
                    print(f"  -> humatch_classify on: {h}")
                elif t["name"] == "humatch_humanise":
                    h = tool_input.get("heavy", "")[:20] + "..." if tool_input.get("heavy") else "N/A"
                    print(f"  -> humatch_humanise on: {h}")
            print()

        # Print agent response
        print("AGENT RESPONSE:")
        print("-" * 70)
        print(response)
        print("-" * 70)

        # Extract sequences from response
        agent_sequences = extract_sequences(response)
        ref = case["reference_sequence"]

        print("\n--- SEQUENCE COMPARISON ---")

        # Calculate similarity
        vh_similarity = None
        vl_similarity = None
        exact_match = False

        if agent_sequences["VH"]:
            vh_similarity = calculate_sequence_similarity(agent_sequences["VH"], ref["VH"])
            print(f"\nVH Similarity: {vh_similarity['identity_percent']}%")
            if vh_similarity.get("mismatches"):
                print(f"   Mismatches: {vh_similarity['mismatches']}")
        else:
            print("\nVH: Could not extract from response")

        if agent_sequences["VL"]:
            vl_similarity = calculate_sequence_similarity(agent_sequences["VL"], ref["VL"])
            print(f"\nVL Similarity: {vl_similarity['identity_percent']}%")
            if vl_similarity.get("mismatches"):
                print(f"   Mismatches: {vl_similarity['mismatches']}")
        else:
            print("\nVL: Could not extract from response")

        # Check exact match
        if vh_similarity and vl_similarity:
            exact_match = vh_similarity.get("identical", False) and vl_similarity.get("identical", False)
            print(f"\nExact Match: {'YES' if exact_match else 'NO'}")

        # Serialize conversation for JSON (handle non-serializable content)
        def serialize_conversation(conv):
            """Convert conversation to JSON-serializable format."""
            serialized = []
            for msg in conv:
                if isinstance(msg, dict):
                    serialized_msg = {"role": msg.get("role", "unknown")}
                    content = msg.get("content", "")
                    if isinstance(content, str):
                        serialized_msg["content"] = content
                    elif isinstance(content, list):
                        # Handle list of content blocks (tool_use, tool_result, text, etc.)
                        serialized_content = []
                        for block in content:
                            if hasattr(block, 'type'):
                                # Anthropic content block object
                                block_dict = {"type": block.type}
                                if hasattr(block, 'text'):
                                    block_dict["text"] = block.text
                                if hasattr(block, 'name'):
                                    block_dict["name"] = block.name
                                if hasattr(block, 'input'):
                                    block_dict["input"] = block.input
                                if hasattr(block, 'id'):
                                    block_dict["id"] = block.id
                                serialized_content.append(block_dict)
                            elif isinstance(block, dict):
                                serialized_content.append(block)
                            else:
                                serialized_content.append(str(block))
                        serialized_msg["content"] = serialized_content
                    else:
                        serialized_msg["content"] = str(content)
                    serialized.append(serialized_msg)
                else:
                    serialized.append(str(msg))
            return serialized

        # Evaluate properties for both agent output and reference
        print("\n--- PROPERTY EVALUATION ---")

        agent_properties = {}
        reference_properties = {}

        # Evaluate agent's output (if sequences were extracted)
        if agent_sequences["VH"] and agent_sequences["VL"]:
            agent_properties = evaluate_properties(
                agent_sequences["VH"],
                agent_sequences["VL"],
                label="agent output"
            )
            if agent_properties.get("humanness", {}).get("cnn_p"):
                print(f"  Agent CNN_P: {agent_properties['humanness']['cnn_p']}")
        else:
            agent_properties = {"error": "Could not extract sequences from agent response"}
            print("  Agent: Could not evaluate (no sequences extracted)")

        # Evaluate reference sequence
        reference_properties = evaluate_properties(
            ref["VH"],
            ref["VL"],
            label="reference"
        )
        if reference_properties.get("humanness", {}).get("cnn_p"):
            print(f"  Reference CNN_P: {reference_properties['humanness']['cnn_p']}")

        # Build result entry with full agent interaction
        result_entry = {
            "case_id": case["case_id"],
            "category": case["category"],
            "optimize": case["optimize"],
            "constraints": case["constraints"],
            "starting_sequence": case["starting_sequence"],
            "reference_sequence": case["reference_sequence"],
            "agent_interaction": {
                "final_response": response,
                "tools_used": tools_used,
                "full_conversation": serialize_conversation(full_conversation)
            },
            "agent_sequences": agent_sequences,
            "similarity": {
                "VH": vh_similarity,
                "VL": vl_similarity
            },
            "exact_match": exact_match,
            "property_scores": {
                "agent": agent_properties,
                "reference": reference_properties
            }
        }

        results.append(result_entry)

        if interactive and i < len(cases):
            input("\n[Press Enter for next test]\n")

    # Summary
    print("\n" + "=" * 70)
    print("BENCHMARK SUMMARY")
    print("=" * 70)

    total = len(results)
    exact_matches = sum(1 for r in results if r.get("exact_match"))

    print(f"\nTotal Cases: {total}")
    print(f"Exact Matches: {exact_matches}/{total}")

    print("\nPer-Case Results:")
    for r in results:
        vh_sim = r["similarity"]["VH"]
        vl_sim = r["similarity"]["VL"]
        vh_pct = vh_sim["identity_percent"] if vh_sim else "N/A"
        vl_pct = vl_sim["identity_percent"] if vl_sim else "N/A"
        status = "EXACT" if r["exact_match"] else "PARTIAL"

        # Get humanness scores
        agent_cnn = r["property_scores"]["agent"].get("humanness", {}).get("cnn_p", "N/A")
        ref_cnn = r["property_scores"]["reference"].get("humanness", {}).get("cnn_p", "N/A")

        print(f"  [{status}] {r['case_id']}: VH={vh_pct}%, VL={vl_pct}%")
        print(f"           Humanness - Agent: {agent_cnn}, Reference: {ref_cnn}")

    # Save log
    saved_path = save_benchmark_log(results, log_path, level)
    print(f"\nLog saved to: {saved_path}")

    print("\n" + "=" * 70)

    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run antibody agent Level 2 benchmark")
    parser.add_argument("--test", "-t", nargs="+", help="Run specific test IDs")
    parser.add_argument("--quick", "-q", action="store_true", help="Non-interactive mode")
    parser.add_argument("--list", "-l", action="store_true", help="List all test cases")
    parser.add_argument("--json", "-j", type=str, help="Path to benchmark JSON file")
    parser.add_argument("--output", "-o", type=str, help="Path to save log file")
    args = parser.parse_args()

    if args.list:
        cases = load_benchmark_cases(args.json)
        print("Available Level 2 Test Cases:")
        print("-" * 50)
        for case in cases:
            print(f"  {case['case_id']}: {case['starting_sequence']['name']} → {case['reference_sequence']['name']}")
            print(f"       Optimize: {', '.join(case['optimize'])}")
        sys.exit(0)

    run_benchmark(case_ids=args.test, interactive=not args.quick, json_path=args.json, log_path=args.output)
