#!/usr/bin/env python3
"""
Main Test Runner for Antibody Agent

Usage:
    python tests/run_tests.py              # Run all tests interactively
    python tests/run_tests.py --quick      # Run without pauses
    python tests/run_tests.py --csv        # Test CSV batch processing only
    python tests/run_tests.py --hallucination  # Run hallucination tests only
"""

import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def test_tool_availability():
    """Test which tools are available"""
    print("=" * 60)
    print("TOOL AVAILABILITY CHECK")
    print("=" * 60)

    from claude_agent import execute_tool

    tools_status = {}

    # Test sequences
    TEST_HEAVY = "EVQLQQSGAELVKPGASVKISCKASGYTFTSYNMHWVKQTPGQGLEWIGAIYPGNGDTSYNQKFKGKATLTADKSSSTAYMQLSSLTSEDSAVYYCARYDYYGSSYFDYWGQGTTLTVSS"
    TEST_LIGHT = "DIVMTQSPLSLPVSLGDQASISCRSSQSLVHSNGNTYLHWYLQKPGQSPKLLIYKVSNRFSGVPDRFSGSGSGTDFTLKISRVEAEDLGVYYCFQGSHVPRTFGGGTKLEIK"

    # Test each tool
    tools_to_test = [
        ("humatch_classify", {"heavy": TEST_HEAVY, "light": TEST_LIGHT}),
        ("humatch_humanise", {"heavy": TEST_HEAVY, "light": TEST_LIGHT}),
        ("predict_structure", {"heavy": TEST_HEAVY, "light": TEST_LIGHT}),
        ("check_liabilities", {"sequence": TEST_HEAVY}),
        ("run_tap", {"heavy": TEST_HEAVY, "light": TEST_LIGHT}),
        ("python_execute", {"code": "result = 1 + 1", "description": "test"}),
        ("memory_list", {}),
    ]

    print()
    for tool_name, params in tools_to_test:
        print(f"Testing {tool_name}...", end=" ")
        try:
            result = execute_tool(tool_name, params)
            if result.get("success"):
                print("OK")
                tools_status[tool_name] = True
            else:
                error = result.get("error", "unknown")[:50]
                print(f"UNAVAILABLE ({error})")
                tools_status[tool_name] = False
        except Exception as e:
            print(f"ERROR ({str(e)[:50]})")
            tools_status[tool_name] = False

    print()
    available = sum(tools_status.values())
    total = len(tools_status)
    print(f"Available: {available}/{total} tools")
    print("=" * 60)

    return tools_status


def test_csv_batch():
    """Test CSV batch processing"""
    print("\n" + "=" * 60)
    print("CSV BATCH PROCESSING TEST")
    print("=" * 60)

    from claude_agent import execute_tool

    csv_path = Path(__file__).parent / "data" / "test_antibodies.csv"

    if not csv_path.exists():
        print(f"ERROR: Test CSV not found at {csv_path}")
        return False

    print(f"\nTest CSV: {csv_path}")
    print("\nContents:")
    with open(csv_path) as f:
        print(f.read())

    print("-" * 60)
    print("Testing humatch_classify with CSV...")

    result = execute_tool("humatch_classify", {
        "csv_file": str(csv_path),
        "heavy_col": "heavy",
        "light_col": "light",
        "name_col": "name"
    })

    print(f"\nResult: {result}")

    if result.get("success"):
        print("\nCSV batch processing: OK")
        return True
    else:
        print(f"\nCSV batch processing: FAILED - {result.get('error')}")
        return False


def test_python_execute():
    """Test the python_execute tool"""
    print("\n" + "=" * 60)
    print("PYTHON EXECUTE TEST")
    print("=" * 60)

    from claude_agent import execute_tool

    test_cases = [
        {
            "name": "Simple math",
            "code": "result = 2 + 2\nprint(f'Result: {result}')",
            "should_succeed": True
        },
        {
            "name": "Parse table to CSV",
            "code": """
import csv
data = [
    {"name": "Ab1", "heavy": "EVQL", "light": "DIVM"},
    {"name": "Ab2", "heavy": "QVQL", "light": "DIQM"},
]
with open("test_output.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["name", "heavy", "light"])
    writer.writeheader()
    writer.writerows(data)
output_file = "test_output.csv"
print(f"Created: {output_file}")
""",
            "should_succeed": True
        },
        {
            "name": "Blocked: network access",
            "code": "import requests",
            "should_succeed": False
        },
        {
            "name": "Blocked: subprocess",
            "code": "import subprocess; subprocess.run(['ls'])",
            "should_succeed": False
        },
    ]

    results = []
    for test in test_cases:
        print(f"\nTest: {test['name']}")
        print(f"Code: {test['code'][:60]}...")

        result = execute_tool("python_execute", {
            "code": test["code"],
            "description": test["name"]
        })

        success = result.get("success", False)
        expected = test["should_succeed"]

        if success == expected:
            print(f"Result: OK (success={success} as expected)")
            results.append(True)
        else:
            print(f"Result: FAIL (success={success}, expected {expected})")
            print(f"Details: {result}")
            results.append(False)

    passed = sum(results)
    print(f"\nPython execute tests: {passed}/{len(results)} passed")
    return all(results)


def test_agent_responses():
    """Test agent responses with real prompts"""
    print("\n" + "=" * 60)
    print("AGENT RESPONSE TESTS")
    print("=" * 60)

    from claude_agent import create_agent, chat

    TEST_HEAVY = "EVQLQQSGAELVKPGASVKISCKASGYTFTSYNMHWVKQTPGQGLEWIGAIYPGNGDTSYNQKFKGKATLTADKSSSTAYMQLSSLTSEDSAVYYCARYDYYGSSYFDYWGQGTTLTVSS"
    TEST_LIGHT = "DIVMTQSPLSLPVSLGDQASISCRSSQSLVHSNGNTYLHWYLQKPGQSPKLLIYKVSNRFSGVPDRFSGSGSGTDFTLKISRVEAEDLGVYYCFQGSHVPRTFGGGTKLEIK"

    tests = [
        {
            "name": "Score humanness",
            "prompt": f"What is the humanness score for Heavy: {TEST_HEAVY} Light: {TEST_LIGHT}",
            "check": lambda r: "cnn" in r.lower() or "score" in r.lower() or "human" in r.lower()
        },
        {
            "name": "Check liabilities",
            "prompt": f"Check this sequence for liabilities: {TEST_HEAVY}",
            "check": lambda r: "liabil" in r.lower() or "risk" in r.lower() or "deamid" in r.lower()
        },
    ]

    client = create_agent()
    results = []

    for test in tests:
        print(f"\n{'='*60}")
        print(f"Test: {test['name']}")
        print(f"{'='*60}")
        print(f"Prompt: {test['prompt'][:80]}...")

        conversation = []
        result = chat(client, conversation, test['prompt'])
        response = result['response']

        print(f"\nResponse ({len(response)} chars):")
        print(response[:300])
        if len(response) > 300:
            print(f"... [{len(response) - 300} more chars]")

        passed = test['check'](response)
        print(f"\nCheck: {'PASS' if passed else 'FAIL'}")
        results.append(passed)

        input("\n[Press Enter to continue]")

    passed = sum(results)
    print(f"\nAgent response tests: {passed}/{len(results)} passed")
    return all(results)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Run agent tests")
    parser.add_argument("--quick", action="store_true", help="Skip interactive pauses")
    parser.add_argument("--csv", action="store_true", help="Only run CSV tests")
    parser.add_argument("--hallucination", action="store_true", help="Only run hallucination tests")
    parser.add_argument("--tools", action="store_true", help="Only check tool availability")
    args = parser.parse_args()

    print("=" * 60)
    print("ANTIBODY AGENT TEST SUITE")
    print("=" * 60)
    print()

    if args.tools:
        test_tool_availability()
        return

    if args.csv:
        test_csv_batch()
        return

    if args.hallucination:
        from test_hallucination import run_hallucination_tests
        run_hallucination_tests(verbose=not args.quick)
        return

    # Run all tests
    print("Running comprehensive test suite...\n")

    # 1. Tool availability
    tools_status = test_tool_availability()

    # 2. Python execute
    test_python_execute()

    # 3. CSV batch (if humatch available)
    if tools_status.get("humatch_classify"):
        test_csv_batch()
    else:
        print("\nSkipping CSV batch test (humatch_classify unavailable)")

    # 4. Agent responses
    if not args.quick:
        test_agent_responses()

    # 5. Hallucination tests
    print("\n" + "=" * 60)
    print("HALLUCINATION TESTS")
    print("=" * 60)
    print("Run with: python tests/test_hallucination.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
