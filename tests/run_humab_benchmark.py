#!/usr/bin/env python
"""
Run the HumAb benchmark: one claude -p invocation per case, sequentially.

Each case gets a fresh context window to avoid degradation over 25 cases.

Usage:
    python tests/run_humab_benchmark.py                    # all 25 cases
    python tests/run_humab_benchmark.py --cases 1,3,5      # specific cases
    python tests/run_humab_benchmark.py --dry-run           # print prompts only
    python tests/run_humab_benchmark.py --config freeform   # ablation config
"""

import argparse
import csv
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_INPUT = PROJECT_ROOT / "data" / "benchmark_input.csv"
REFERENCE_CONFIGS = {
    "full": PROJECT_ROOT / "abagent_reference.md",
    "freeform": PROJECT_ROOT / "tests" / "configs" / "ablation_freeform.md",
    "minimal": PROJECT_ROOT / "tests" / "configs" / "ablation_minimal.md",
}


def build_prompt(case_id, heavy, light, case_dir):
    return (
        f"Optimize this antibody for therapeutic use. Follow the gated optimization "
        f"workflow exactly. Provide your top 5 candidates ranked best-first.\n\n"
        f"VH: {heavy}\n"
        f"VL: {light}\n\n"
        f"Use this as your output directory (already created): {case_dir}\n"
        f"Save results to: {case_dir}/results_case_{case_id}.csv\n"
        f"Include a case_id column with value {case_id} in every row."
    )


def main():
    parser = argparse.ArgumentParser(
        description="Run HumAb benchmark — one fresh claude session per case, sequentially"
    )
    parser.add_argument(
        "--cases", type=str, default=None,
        help="Comma-separated case IDs to run (default: all 25)"
    )
    parser.add_argument(
        "--model", default="opus",
        help="Model to use (default: opus)"
    )
    parser.add_argument(
        "--config", default="full", choices=["full", "freeform", "minimal"],
        help="Reference config / system prompt (default: full)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Print prompts and commands without launching claude"
    )
    parser.add_argument(
        "--output-dir", default=None,
        help="Override output directory (default: outputs/benchmark_<config>_<timestamp>)"
    )
    parser.add_argument(
        "--timeout", type=int, default=3600,
        help="Timeout per case in seconds (default: 3600)"
    )
    parser.add_argument(
        "--max-budget", type=float, default=None,
        help="Max dollar budget per case (passed to --max-budget-usd)"
    )
    args = parser.parse_args()

    # Create output dir
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = PROJECT_ROOT / "outputs" / f"benchmark_{args.config}_{timestamp}"

    # Read cases from CSV
    cases = []
    with open(BENCHMARK_INPUT) as f:
        reader = csv.DictReader(f)
        for row in reader:
            cases.append(row)

    # Filter if --cases specified
    if args.cases:
        case_ids = set(int(c.strip()) for c in args.cases.split(","))
        cases = [c for c in cases if int(c["case_id"]) in case_ids]

    if not cases:
        print("No cases to run.")
        sys.exit(1)

    # Read reference config content
    config_path = REFERENCE_CONFIGS[args.config]
    if not config_path.exists():
        print(f"Config file not found: {config_path}")
        sys.exit(1)
    reference_content = config_path.read_text()

    print(f"HumAb Benchmark Runner")
    print(f"  Cases: {len(cases)} ({', '.join(c['case_id'] for c in cases)})")
    print(f"  Config: {args.config} ({config_path.name})")
    print(f"  Model: {args.model}")
    print(f"  Output: {output_dir}")
    print(f"  Timeout: {args.timeout}s per case")
    if args.max_budget:
        print(f"  Budget: ${args.max_budget:.2f} per case")
    print()

    if not args.dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    results_summary = []

    for i, case in enumerate(cases):
        case_id = case["case_id"]
        heavy = case["heavy"]
        light = case["light"]
        case_dir = output_dir / f"case_{case_id}"

        prompt = build_prompt(case_id, heavy, light, case_dir)

        print(f"{'='*60}")
        print(f"Case {case_id}  ({i+1}/{len(cases)})")
        print(f"{'='*60}")

        if args.dry_run:
            print(f"Output dir: {case_dir}")
            print(f"Prompt:\n{prompt}\n")
            cmd = _build_cmd(prompt, args, reference_content, case_dir)
            print(f"Command: {' '.join(cmd[:6])} ... (truncated)\n")
            continue

        case_dir.mkdir(parents=True, exist_ok=True)

        cmd = _build_cmd(prompt, args, reference_content, case_dir)

        log_file = case_dir / "claude_output.log"
        err_file = case_dir / "claude_error.log"

        print(f"  Launching claude -p ... (log: {log_file})")
        start = datetime.now()

        # Unset CLAUDECODE so nested launch works
        env = os.environ.copy()
        env.pop("CLAUDECODE", None)

        try:
            with open(log_file, "w") as lf, open(err_file, "w") as ef:
                result = subprocess.run(
                    cmd, stdout=lf, stderr=ef,
                    cwd=str(case_dir), env=env,
                    timeout=args.timeout
                )
            returncode = result.returncode
        except subprocess.TimeoutExpired:
            returncode = -1
            print(f"  TIMEOUT after {args.timeout}s")

        elapsed = (datetime.now() - start).total_seconds()

        # Check for results file
        results_csv = case_dir / f"results_case_{case_id}.csv"
        if results_csv.exists():
            status = "OK"
        elif returncode != 0:
            status = f"FAILED (rc={returncode})"
        else:
            status = "MISSING RESULTS"

        print(f"  Done in {elapsed:.0f}s — {status}")
        results_summary.append({
            "case_id": case_id,
            "status": status,
            "elapsed_s": round(elapsed),
            "returncode": returncode,
        })

    # Print summary
    if not args.dry_run and results_summary:
        print(f"\n{'='*60}")
        print("SUMMARY")
        print(f"{'='*60}")
        ok = sum(1 for r in results_summary if r["status"] == "OK")
        total = len(results_summary)
        total_time = sum(r["elapsed_s"] for r in results_summary)
        print(f"  {ok}/{total} cases produced results")
        print(f"  Total time: {total_time//60}m {total_time%60}s")
        for r in results_summary:
            print(f"  Case {r['case_id']}: {r['status']} ({r['elapsed_s']}s)")
        print(f"\nEvaluate with:")
        print(f"  python tests/evaluate_humab_benchmark.py {output_dir}")

        # Save summary JSON
        import json
        summary_path = output_dir / "run_summary.json"
        with open(summary_path, "w") as f:
            json.dump({
                "config": args.config,
                "model": args.model,
                "timestamp": timestamp,
                "cases": results_summary,
            }, f, indent=2)
        print(f"  Run summary saved to: {summary_path}")


def _build_cmd(prompt, args, reference_content, case_dir):
    """Build the claude CLI command."""
    cmd = [
        "claude", "-p", prompt,
        "--model", args.model,
        "--append-system-prompt", reference_content,
        "--dangerously-skip-permissions",
        "--add-dir", str(PROJECT_ROOT),
    ]
    if args.max_budget:
        cmd += ["--max-budget-usd", str(args.max_budget)]
    return cmd


if __name__ == "__main__":
    main()
