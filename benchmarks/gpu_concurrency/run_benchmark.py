"""GPU concurrency benchmark for ABagent.

Tests whether a GPU broker / lock is needed by measuring three scenarios:
1. Serial baseline   -- each tool run alone
2. Mixed parallel    -- 4 heterogeneous GPU tools launched simultaneously
3. LICHEN collision  -- 2 LICHEN runs launched simultaneously (the documented hot spot)

Each scenario is repeated TRIALS times. Per-call wall time and nvidia-smi
samples are written to <out_dir>. Final report at <out_dir>/report.md.

Run from anywhere; results land in benchmarks/gpu_concurrency/results_<ts>/.
"""

import csv
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path("/scratch/fast/ziv/ABagent")
sys.path.insert(0, str(ROOT))

PYTHONPATH = str(ROOT)
TRIALS = 2  # 3 inflates wall time when LICHEN collision slows down significantly
SAMPLE_INTERVAL_S = 1.0

# Real antibody from HumAb_benchmark_input.csv (Herceptin)
HEAVY = "QVQLQQSGPELVKPGASLKLSCTASGFNIKDTYIHWVKQRPEQGLEWIGRIYPTNGYTRYDPKFQDKATITADTSSNTAYLQVSRLTSEDTAVYYCSRWGGDGFYAMDYWGQGASVTVSS"
LIGHT = "DIVMTQSHKFMSTSVGDRVSITCKASQDVNTAVAWYQQKPGHSPKLLIYSASFRYTGVPDRFTGNRSGTDFTFTISSVQAEDLAVYYCQQHYTTPPTFGGGTKVEIK"
PDB_FILE = str(ROOT / "Original.pdb")  # used for AntiFold

# Each tool is one in-process Python invocation that imports claude_agent and
# calls execute_<tool>. Subprocess so concurrency is real OS-level parallelism.
# Detection: tools return dicts. We treat success as: dict returned AND no
# 'error' key AND (success=True OR no success field). Print OK/ERR + a short
# tag so the harness can grep stdout.
_OK_CHECK = (
    "ok = isinstance(r, dict) and 'error' not in r and r.get('success', True); "
    "print('BENCH:OK' if ok else 'BENCH:ERR ' + str(r)[:200])"
)
TOOL_CALLS = {
    "antifold": (
        "from claude_agent import execute_run_antifold; "
        f"r = execute_run_antifold(pdb_file='{PDB_FILE}', num_sequences=4); "
        + _OK_CHECK
    ),
    "humatch_humanise": (
        "from claude_agent import execute_humatch_humanise; "
        f"r = execute_humatch_humanise(heavy='{HEAVY}', light='{LIGHT}'); "
        + _OK_CHECK
    ),
    "ablang2_score": (
        "from claude_agent import execute_ablang2_score; "
        f"r = execute_ablang2_score(heavy='{HEAVY}', light='{LIGHT}'); "
        + _OK_CHECK
    ),
    "predict_structure": (
        "from claude_agent import execute_predict_structure; "
        f"r = execute_predict_structure(heavy='{HEAVY}', light='{LIGHT}', output_name='bench_struct'); "
        + _OK_CHECK
    ),
    "lichen": (
        "from claude_agent import execute_run_lichen; "
        f"r = execute_run_lichen(heavy='{HEAVY}', n=4); "
        + _OK_CHECK
    ),
}


def launch_tool(name: str, run_dir: Path) -> dict:
    """Launch a single tool in a subprocess. Returns {name, start, end, returncode, stdout_tail}."""
    log_path = run_dir / f"{name}_{int(time.time()*1000)}.log"
    cmd = ["python", "-c", TOOL_CALLS[name]]
    env = os.environ.copy()
    env["PYTHONPATH"] = PYTHONPATH
    env["TMPDIR"] = str(run_dir)
    start = time.time()
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(run_dir),
        timeout=900,
    )
    end = time.time()
    log_path.write_text(
        f"=== STDOUT ===\n{proc.stdout}\n=== STDERR ===\n{proc.stderr}\n"
    )
    return {
        "tool": name,
        "start": start,
        "end": end,
        "duration": round(end - start, 2),
        "returncode": proc.returncode,
        "ok": proc.returncode == 0 and "BENCH:OK" in proc.stdout,
        "log": str(log_path.name),
    }


def gpu_sampler(stop_flag: dict, csv_path: Path):
    """Sample nvidia-smi every SAMPLE_INTERVAL_S, write to CSV until stop_flag['stop']."""
    with csv_path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "gpu_index", "mem_used_mb", "mem_free_mb", "util_pct"])
        while not stop_flag.get("stop"):
            try:
                out = subprocess.check_output(
                    [
                        "nvidia-smi",
                        "--query-gpu=index,memory.used,memory.free,utilization.gpu",
                        "--format=csv,noheader,nounits",
                    ],
                    text=True,
                    timeout=5,
                )
                ts = datetime.now().isoformat(timespec="milliseconds")
                for line in out.strip().splitlines():
                    parts = [p.strip() for p in line.split(",")]
                    writer.writerow([ts, *parts])
                f.flush()
            except Exception as e:
                writer.writerow([datetime.now().isoformat(), "ERR", str(e), "", ""])
            time.sleep(SAMPLE_INTERVAL_S)


def run_scenario(name: str, jobs: list, run_dir: Path) -> dict:
    """Launch all jobs in parallel (or one at a time for serial), with nvidia-smi sampling."""
    scen_dir = run_dir / name
    scen_dir.mkdir(parents=True, exist_ok=True)
    sampler_csv = scen_dir / "nvidia_smi.csv"
    stop = {"stop": False}

    with ThreadPoolExecutor(max_workers=1) as sampler_pool:
        sampler_pool.submit(gpu_sampler, stop, sampler_csv)

        scen_start = time.time()
        results = []
        if name.startswith("serial"):
            # one at a time
            for tool in jobs:
                results.append(launch_tool(tool, scen_dir))
        else:
            # all at once
            with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
                futs = [pool.submit(launch_tool, t, scen_dir) for t in jobs]
                for fut in as_completed(futs):
                    results.append(fut.result())
        scen_end = time.time()
        stop["stop"] = True
        time.sleep(SAMPLE_INTERVAL_S + 0.2)  # let sampler finish current iter

    return {
        "scenario": name,
        "wall_time": round(scen_end - scen_start, 2),
        "jobs": results,
    }


def main():
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out_dir = Path(__file__).parent / f"results_{ts}"
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"[bench] writing to {out_dir}")

    scenarios = {
        "serial_each": list(TOOL_CALLS.keys()),
        "mixed_parallel_4": ["antifold", "humatch_humanise", "ablang2_score", "predict_structure"],
        "lichen_collision_2x": ["lichen", "lichen"],
    }

    all_results = {}
    for sname, jobs in scenarios.items():
        all_results[sname] = []
        for trial in range(TRIALS):
            tag = f"{sname}_trial{trial+1}"
            print(f"[bench] running {tag} ({len(jobs)} jobs)...")
            r = run_scenario(tag, jobs, out_dir)
            print(f"[bench]   wall={r['wall_time']}s, jobs={[(j['tool'], j['duration'], j['ok']) for j in r['jobs']]}")
            all_results[sname].append(r)

    # write raw json
    (out_dir / "results.json").write_text(json.dumps(all_results, indent=2))
    write_report(out_dir, all_results)
    print(f"[bench] done. report: {out_dir / 'report.md'}")


def write_report(out_dir: Path, results: dict):
    lines = ["# GPU concurrency benchmark report", "", f"Generated: {datetime.now().isoformat()}", ""]

    # serial baseline -> per-tool average
    serial_runs = results.get("serial_each", [])
    serial_baseline = {}
    if serial_runs:
        for tool in TOOL_CALLS:
            durs = [j["duration"] for r in serial_runs for j in r["jobs"] if j["tool"] == tool and j["ok"]]
            if durs:
                serial_baseline[tool] = sum(durs) / len(durs)

    lines += ["## Serial baseline (per-tool, mean across trials)", ""]
    lines.append("| tool | mean duration (s) |")
    lines.append("|---|---|")
    for tool, d in serial_baseline.items():
        lines.append(f"| {tool} | {d:.1f} |")
    lines.append("")

    for sname in ("mixed_parallel_4", "lichen_collision_2x"):
        runs = results.get(sname, [])
        if not runs:
            continue
        lines += [f"## {sname}", ""]
        lines.append("| trial | wall (s) | per-job durations | all OK? |")
        lines.append("|---|---|---|---|")
        for i, r in enumerate(runs, 1):
            jdurs = ", ".join(f"{j['tool']}={j['duration']}s" for j in r["jobs"])
            ok = all(j["ok"] for j in r["jobs"])
            lines.append(f"| {i} | {r['wall_time']} | {jdurs} | {ok} |")

        # slowdown factor: per-job mean parallel duration / serial baseline
        slowdowns = []
        for r in runs:
            for j in r["jobs"]:
                base = serial_baseline.get(j["tool"])
                if base and j["ok"]:
                    slowdowns.append((j["tool"], j["duration"] / base))
        if slowdowns:
            lines.append("")
            lines.append("Per-tool slowdown vs serial baseline (parallel_dur / serial_dur):")
            lines.append("")
            lines.append("| tool | slowdown factor (mean across observations) |")
            lines.append("|---|---|")
            agg = {}
            for tool, factor in slowdowns:
                agg.setdefault(tool, []).append(factor)
            for tool, factors in agg.items():
                lines.append(f"| {tool} | {sum(factors)/len(factors):.2f}x |")
            lines.append("")

    lines += [
        "## Interpretation guide",
        "",
        "- Slowdown < 1.3x and all OK → no broker needed. Delete planned GPU work.",
        "- LICHEN collision >> 1.3x → keep LICHEN-only lock; skip full broker.",
        "- Mixed parallel OOMs or significant slowdown → full broker warranted.",
        "- LICHEN collision close to 1.0x → remove the LICHEN warning from abagent_reference.md.",
    ]
    (out_dir / "report.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
