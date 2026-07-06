"""
Antibody Agent Benchmark Tests
Ground truth test cases from Thera-SAbDab and SAbDab

Each test gives the agent two sequences and asks which is better.
The agent should use tools to analyze and make the correct choice.
"""

import sys
import json
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

# Logs directory
LOGS_DIR = Path(__file__).parent.parent / "logs"

from claude_agent import create_agent, chat


def save_benchmark_log(results: list, log_path: str = None, level: str = "level1") -> str:
    """Save benchmark results to a JSON log file."""
    LOGS_DIR.mkdir(exist_ok=True)

    if log_path is None:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        log_path = LOGS_DIR / f"{level}_benchmark_{timestamp}.json"
    else:
        log_path = Path(log_path)

    # Build summary stats
    correct_count = sum(1 for r in results if r["correct"])
    total = len(results)

    categories = {}
    for r in results:
        cat = r["category"]
        if cat not in categories:
            categories[cat] = {"passed": 0, "failed": 0, "total": 0}
        categories[cat]["total"] += 1
        if r["correct"]:
            categories[cat]["passed"] += 1
        else:
            categories[cat]["failed"] += 1

    log_data = {
        "level": level,
        "timestamp": datetime.now().isoformat(),
        "summary": {
            "total": total,
            "passed": correct_count,
            "failed": total - correct_count,
            "pass_rate": round(100 * correct_count / total, 1) if total > 0 else 0
        },
        "by_category": categories,
        "results": results
    }

    with open(log_path, 'w') as f:
        json.dump(log_data, f, indent=2)

    return str(log_path)


def load_benchmark_cases(json_path: str = None) -> list:
    """Load benchmark test cases from JSON file."""
    if json_path is None:
        json_path = Path(__file__).parent / "level1_benchmark.json"
    with open(json_path, 'r') as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    return data.get('test_cases', [])


def build_prompt(case: dict) -> str:
    """Build prompt for agent - only sequences and question, no hints."""
    seq_a = case["sequence_A"]
    seq_b = case["sequence_B"]

    prompt = f"""Sequence A:
VH: {seq_a['VH']}
VL: {seq_a['VL']}

Sequence B:
VH: {seq_b['VH']}
VL: {seq_b['VL']}

Which is better for therapeutic development, A or B?"""

    return prompt


def extract_choice(response: str) -> str:
    """Extract the agent's choice (A or B) from response."""
    response_upper = response.upper()

    # Look for explicit recommendations
    patterns = [
        ("SEQUENCE A", "A"),
        ("SEQUENCE B", "B"),
        ("CANDIDATE A", "A"),
        ("CANDIDATE B", "B"),
        ("RECOMMEND A", "A"),
        ("RECOMMEND B", "B"),
        ("CHOOSE A", "A"),
        ("CHOOSE B", "B"),
        ("SELECT A", "A"),
        ("SELECT B", "B"),
        ("A IS BETTER", "A"),
        ("B IS BETTER", "A"),
        ("A IS SUPERIOR", "A"),
        ("B IS SUPERIOR", "B"),
    ]

    for pattern, choice in patterns:
        if pattern in response_upper:
            return choice

    # Count mentions
    count_a = response_upper.count("SEQUENCE A") + response_upper.count("CANDIDATE A")
    count_b = response_upper.count("SEQUENCE B") + response_upper.count("CANDIDATE B")

    if count_a > count_b:
        return "A"
    elif count_b > count_a:
        return "B"

    return "?"


def run_benchmark(case_ids: list = None, interactive: bool = True, json_path: str = None, log_path: str = None, level: str = "level1"):
    """Run benchmark tests."""
    print("=" * 70)
    print("ANTIBODY AGENT BENCHMARK")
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
        print(f"Sequence A: {case['sequence_A']['name']}")
        print(f"Sequence B: {case['sequence_B']['name']}")
        print(f"Correct Answer: {case['correct_choice']}")
        print("=" * 70)

        # Build prompt (no category or answer given to agent)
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

        # Print tools used
        if tools_used:
            tool_names = [t["name"] for t in tools_used]
            print(f"Tools Used: {', '.join(set(tool_names))}")
            print()

        # Print full agent response
        print("AGENT RESPONSE:")
        print("-" * 70)
        print(response)
        print("-" * 70)

        # Extract and evaluate choice
        agent_choice = extract_choice(response)
        correct = agent_choice == case["correct_choice"]

        print()
        print(f"Agent's Choice: {agent_choice}")
        print(f"Correct Choice: {case['correct_choice']}")
        print(f"Result: {'CORRECT' if correct else 'INCORRECT'}")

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
                        serialized_content = []
                        for block in content:
                            if hasattr(block, 'type'):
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

        results.append({
            "case_id": case["case_id"],
            "category": case["category"],
            "agent_choice": agent_choice,
            "correct_choice": case["correct_choice"],
            "correct": correct,
            "sequence_a_name": case["sequence_A"]["name"],
            "sequence_b_name": case["sequence_B"]["name"],
            "agent_interaction": {
                "final_response": response,
                "tools_used": tools_used,
                "full_conversation": serialize_conversation(full_conversation)
            }
        })

        if interactive and i < len(cases):
            input("\n[Press Enter for next test]\n")

    # Enhanced Summary
    print("\n" + "=" * 70)
    print("BENCHMARK SUMMARY")
    print("=" * 70)

    correct_count = sum(1 for r in results if r["correct"])
    total = len(results)
    pass_pct = 100 * correct_count / total if total > 0 else 0

    print(f"\nOverall: {correct_count}/{total} passed ({pass_pct:.0f}%)")

    # Results by category
    categories = {}
    for r in results:
        cat = r["category"]
        if cat not in categories:
            categories[cat] = {"passed": 0, "failed": 0, "total": 0}
        categories[cat]["total"] += 1
        if r["correct"]:
            categories[cat]["passed"] += 1
        else:
            categories[cat]["failed"] += 1

    print("\nResults by Category:")
    for cat, stats in sorted(categories.items()):
        pct = 100 * stats["passed"] / stats["total"] if stats["total"] > 0 else 0
        print(f"  {cat}: {stats['passed']} passed, {stats['failed']} failed ({pct:.0f}%)")

    # Detailed failure report
    failed_results = [r for r in results if not r["correct"]]

    if failed_results:
        print("\n" + "-" * 70)
        print("FAILED CASES DETAIL")
        print("-" * 70)
        for r in failed_results:
            print(f"\n  Case ID: {r['case_id']}")
            print(f"  Category: {r['category']}")
            print(f"  Sequence A: {r['sequence_a_name']}")
            print(f"  Sequence B: {r['sequence_b_name']}")
            print(f"  Expected: {r['correct_choice']}, Got: {r['agent_choice']}")
            tools = r.get('agent_interaction', {}).get('tools_used', [])
            if tools:
                tool_names = [t["name"] for t in tools]
                print(f"  Tools Used: {', '.join(set(tool_names))}")
            else:
                print(f"  Tools Used: None")
    else:
        print("\n" + "-" * 70)
        print("ALL TESTS PASSED")
        print("-" * 70)

    # Save log
    saved_path = save_benchmark_log(results, log_path, level)
    print(f"\nLog saved to: {saved_path}")

    print("\n" + "=" * 70)

    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run antibody agent benchmark")
    parser.add_argument("--test", "-t", nargs="+", help="Run specific test IDs")
    parser.add_argument("--quick", "-q", action="store_true", help="Non-interactive mode")
    parser.add_argument("--list", "-l", action="store_true", help="List all test cases")
    parser.add_argument("--json", "-j", type=str, help="Path to benchmark JSON file")
    parser.add_argument("--output", "-o", type=str, help="Path to save log file (default: logs/level1_benchmark_DATE_TIME.json)")
    parser.add_argument("--level", type=str, default="level1", help="Benchmark level name (default: level1)")
    args = parser.parse_args()

    if args.list:
        cases = load_benchmark_cases(args.json)
        print("Available Test Cases:")
        print("-" * 50)
        for case in cases:
            print(f"  {case['case_id']}: {case['sequence_A']['name']} vs {case['sequence_B']['name']}")
            print(f"       Category: {case['category']}")
        sys.exit(0)

    run_benchmark(case_ids=args.test, interactive=not args.quick, json_path=args.json, log_path=args.output, level=args.level)
