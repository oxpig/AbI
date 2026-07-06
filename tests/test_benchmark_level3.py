"""
Antibody Agent Level 3 Benchmark Tests
Issue Diagnosis - agent must identify known problems in antibody sequence pairs

Each test gives the agent an antibody pair with a known issue.
The agent should use tools to diagnose the problem.
Evaluation uses keyword matching against expected issue patterns.
"""

import sys
import json
import re
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from claude_agent import create_agent, chat

# Logs directory
LOGS_DIR = Path(__file__).parent.parent / "logs"


def load_benchmark_cases(json_path: str = None) -> list:
    """Load benchmark test cases from JSON file."""
    if json_path is None:
        json_path = Path(__file__).parent / "level3_benchmark.json"
    with open(json_path, 'r') as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    return data.get('test_cases', [])


def save_benchmark_log(results: list, log_path: str = None, level: str = "level3") -> str:
    """Save benchmark results to a JSON log file."""
    LOGS_DIR.mkdir(exist_ok=True)

    if log_path is None:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        log_path = LOGS_DIR / f"{level}_benchmark_{timestamp}.json"
    else:
        log_path = Path(log_path)

    # Build summary stats
    total = len(results)
    correct_count = sum(1 for r in results if r["correct"])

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


def build_prompt(case: dict) -> str:
    """Build diagnosis prompt for agent - sequences only, no hints about the issue."""
    heavy = case["heavy"]
    light = case["light"]

    prompt = f"""I have the following antibody sequence pair. Please analyze it thoroughly and identify any issues or problems.

Heavy chain (VH):
{heavy}

Light chain (VL):
{light}

Use your tools to assess this antibody. Report any problems you find with the sequences, including issues with identity, sequence quality, humanness, and developability."""

    return prompt


def evaluate_response(response: str, case: dict) -> dict:
    """Evaluate agent response against expected keywords for the issue.

    Returns dict with:
        - correct: bool (main pass/fail)
        - partial_credit: float (0.0-1.0)
        - keyword_score: int (number of keywords matched)
        - max_keyword_score: int (total keywords available)
        - matched_keywords: list of matched keywords
        - chain_correct: bool or None (for humanness cases)
    """
    response_lower = response.lower()
    expected_keywords = case["expected_keywords"]
    min_keywords = case.get("min_keywords", 1)

    # Check keyword matches (case-insensitive)
    matched = []
    for kw in expected_keywords:
        try:
            if re.search(kw.lower(), response_lower):
                matched.append(kw)
        except re.error:
            # Fall back to plain substring match if regex is invalid
            if kw.lower() in response_lower:
                matched.append(kw)

    keyword_score = len(matched)
    max_keyword_score = len(expected_keywords)
    partial_credit = keyword_score / max_keyword_score if max_keyword_score > 0 else 0.0

    # A case is "correct" if at least min_keywords matched
    correct = keyword_score >= min_keywords

    # For HUMANNESS cases, also check chain specificity
    chain_correct = None
    chain_specificity = case.get("chain_specificity")
    if chain_specificity and correct:
        chain_correct = _check_chain_specificity(response_lower, chain_specificity)

    return {
        "correct": correct,
        "partial_credit": round(partial_credit, 3),
        "keyword_score": keyword_score,
        "max_keyword_score": max_keyword_score,
        "matched_keywords": matched,
        "chain_correct": chain_correct
    }


def _check_chain_specificity(response_lower: str, expected_chain: str) -> bool:
    """Check if agent correctly identified which chain has the issue."""
    heavy_phrases = [
        "heavy chain", "vh", "cnn_h"
    ]
    light_phrases = [
        "light chain", "vl", "cnn_l"
    ]

    mentions_heavy = any(p in response_lower for p in heavy_phrases)
    mentions_light = any(p in response_lower for p in light_phrases)

    if expected_chain == "heavy":
        return mentions_heavy
    elif expected_chain == "light":
        return mentions_light
    elif expected_chain == "both":
        return mentions_heavy and mentions_light
    return True


def serialize_conversation(conv: list) -> list:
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


def run_benchmark(case_ids: list = None, interactive: bool = True,
                  json_path: str = None, log_path: str = None,
                  level: str = "level3", verbose: bool = True):
    """Run Level 3 benchmark tests."""
    print("=" * 70)
    print("ANTIBODY AGENT LEVEL 3 BENCHMARK")
    print("Issue Diagnosis")
    print("=" * 70)
    print()

    # Load cases from JSON
    all_cases = load_benchmark_cases(json_path)

    # Filter cases if specific IDs provided
    # Supports full case IDs (e.g. L3_SEQQUAL_001) or numeric indices (e.g. 1, 3)
    cases = all_cases
    if case_ids:
        numeric_indices = set()
        name_ids = set()
        for cid in case_ids:
            if cid.isdigit():
                numeric_indices.add(int(cid) - 1)  # 1-based to 0-based
            else:
                name_ids.add(cid)
        cases = [c for i, c in enumerate(all_cases)
                 if c["case_id"] in name_ids or i in numeric_indices]

    print(f"Running {len(cases)} test cases...\n")

    client = create_agent()
    results = []

    for i, case in enumerate(cases, 1):
        print("=" * 70)
        print(f"TEST {i}/{len(cases)}: {case['case_id']}")
        print(f"Category: {case['category']}")
        print(f"Expected Issue: {case['expected_issue']}")
        print(f"Source: {case['source']}")
        print("=" * 70)

        # Build prompt (no hints about the issue)
        prompt = build_prompt(case)

        print("\nPROMPT TO AGENT:")
        print("-" * 70)
        print(prompt)
        print("-" * 70)
        print("\n[Sending to agent...]\n")

        # Get agent response (verbose=True prints live: reasoning, tool calls, inputs, results)
        conversation = []
        try:
            result = chat(client, conversation, prompt, verbose=verbose)
            response = result["response"]
            tools_used = result["tools_used"]
            full_conversation = conversation
        except Exception as e:
            response = f"ERROR: {str(e)}"
            tools_used = []
            full_conversation = []

        # Print tools summary
        if tools_used:
            tool_names = [t["name"] for t in tools_used]
            print(f"\nTools Used: {', '.join(set(tool_names))}")
            for t in tools_used:
                print(f"  -> {t['name']}")
            print()

        # Print full agent response
        print("AGENT RESPONSE:")
        print("-" * 70)
        print(response)
        print("-" * 70)

        # Evaluate response
        eval_result = evaluate_response(response, case)

        print()
        print(f"Expected Issue: {case['expected_issue']}")
        print(f"Keywords Matched: {eval_result['keyword_score']}/{eval_result['max_keyword_score']}")
        print(f"Matched: {eval_result['matched_keywords']}")
        print(f"Partial Credit: {eval_result['partial_credit']:.1%}")
        if eval_result['chain_correct'] is not None:
            print(f"Chain Specificity Correct: {eval_result['chain_correct']}")
        print(f"Result: {'CORRECT' if eval_result['correct'] else 'INCORRECT'}")

        # Check which expected tools were used
        expected_tools = set(case.get("expected_tools", []))
        actual_tools = set(t["name"] for t in tools_used)
        used_expected_tools = expected_tools.issubset(actual_tools) if expected_tools else True

        results.append({
            "case_id": case["case_id"],
            "category": case["category"],
            "expected_issue": case["expected_issue"],
            "source": case["source"],
            "correct": eval_result["correct"],
            "partial_credit": eval_result["partial_credit"],
            "keyword_score": eval_result["keyword_score"],
            "max_keyword_score": eval_result["max_keyword_score"],
            "matched_keywords": eval_result["matched_keywords"],
            "chain_correct": eval_result["chain_correct"],
            "used_expected_tools": used_expected_tools,
            "agent_interaction": {
                "final_response": response,
                "tools_used": tools_used,
                "full_conversation": serialize_conversation(full_conversation)
            }
        })

        if interactive and i < len(cases):
            input("\n[Press Enter for next test]\n")

    # Summary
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
        print(f"  {cat}: {stats['passed']}/{stats['total']} passed ({pct:.0f}%)")

    # Per-case detail
    print("\nPer-Case Results:")
    for r in results:
        status = "PASS" if r["correct"] else "FAIL"
        chain_info = ""
        if r["chain_correct"] is not None:
            chain_info = f" [chain: {'OK' if r['chain_correct'] else 'WRONG'}]"
        tool_info = "tools OK" if r["used_expected_tools"] else "missing expected tools"
        print(f"  [{status}] {r['case_id']}: "
              f"{r['keyword_score']}/{r['max_keyword_score']} keywords, "
              f"credit={r['partial_credit']:.0%}{chain_info} ({tool_info})")

    # Failure detail
    failed_results = [r for r in results if not r["correct"]]
    if failed_results:
        print("\n" + "-" * 70)
        print("FAILED CASES DETAIL")
        print("-" * 70)
        for r in failed_results:
            print(f"\n  Case ID: {r['case_id']}")
            print(f"  Category: {r['category']}")
            print(f"  Expected Issue: {r['expected_issue']}")
            print(f"  Keywords Matched: {r['matched_keywords']}")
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

    parser = argparse.ArgumentParser(description="Run antibody agent Level 3 benchmark (Issue Diagnosis)")
    parser.add_argument("--test", "-t", nargs="+", help="Run specific test IDs")
    parser.add_argument("--quick", "-q", action="store_true", help="Non-interactive mode")
    parser.add_argument("--list", "-l", action="store_true", help="List all test cases")
    parser.add_argument("--json", "-j", type=str, help="Path to benchmark JSON file")
    parser.add_argument("--output", "-o", type=str, help="Path to save log file")
    parser.add_argument("--category", "-c", type=str, help="Run only cases in this category")
    parser.add_argument("--quiet", action="store_true", help="Less verbose output (hide tool inputs/results)")
    args = parser.parse_args()

    if args.list:
        cases = load_benchmark_cases(args.json)
        print("Available Level 3 Test Cases:")
        print("-" * 60)
        for case in cases:
            print(f"  {case['case_id']}: [{case['category']}] {case['expected_issue']}")
            print(f"       Source: {case['source']}")
            print(f"       Description: {case['description']}")
        sys.exit(0)

    # Filter by category if specified
    case_ids = args.test
    if args.category and not case_ids:
        all_cases = load_benchmark_cases(args.json)
        case_ids = [c["case_id"] for c in all_cases if c["category"] == args.category.upper()]

    run_benchmark(case_ids=case_ids, interactive=not args.quick,
                  json_path=args.json, log_path=args.output,
                  verbose=not args.quiet)
