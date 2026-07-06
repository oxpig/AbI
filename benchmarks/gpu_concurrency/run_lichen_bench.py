"""Focused LICHEN concurrency benchmark.

Tests the documented '13x slowdown when two LICHEN calls run in parallel on
the same GPU' at realistic workload sizes. Two configurations:

  A) n=10 (default)
  B) n=10 + filtering=['Humatch']   (the ~3.5min case)

For each config: 2 serial runs (baseline) then 2 parallel runs (collision),
2 trials each. Wall-time per job logged. Report at report_lichen.md.

Runtime estimate:
  A serial     : ~20s * 2       = 40s
  A parallel   : ~20-260s * 2   = 40s-8min
  B serial     : ~210s * 2      = 7min
  B parallel   : ~210-2700s * 2 = 7min-90min   (only run if A is fine)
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
TRIALS = 2

HEAVY = "QVQLQQSGPELVKPGASLKLSCTASGFNIKDTYIHWVKQRPEQGLEWIGRIYPTNGYTRYDPKFQDKATITADTSSNTAYLQVSRLTSEDTAVYYCSRWGGDGFYAMDYWGQGASVTVSS"

_OK_CHECK = (
    "ok = isinstance(r, dict) and 'error' not in r and r.get('success', True); "
    "print('BENCH:OK' if ok else 'BENCH:ERR ' + str(r)[:200])"
)


def call(n: int, filtering: list | None) -> str:
    filt_repr = repr(filtering) if filtering else "None"
    return (
        "from claude_agent import execute_run_lichen; "
        f"r = execute_run_lichen(heavy='{HEAVY}', n={n}, filtering={filt_repr}); "
        + _OK_CHECK
    )


def launch(py_snippet: str, run_dir: Path, tag: str) -> dict:
    log = run_dir / f"{tag}_{int(time.time()*1000)}.log"
    env = os.environ.copy()
    env["PYTHONPATH"] = PYTHONPATH
    env["TMPDIR"] = str(run_dir)
    start = time.time()
    proc = subprocess.run(
        ["python", "-c", py_snippet],
        capture_output=True, text=True, env=env, cwd=str(run_dir), timeout=3600,
    )
    end = time.time()
    log.write_text(f"=== STDOUT ===\n{proc.stdout}\n=== STDERR ===\n{proc.stderr}\n")
    return {
        "tag": tag,
        "duration": round(end - start, 2),
        "ok": proc.returncode == 0 and "BENCH:OK" in proc.stdout,
        "log": log.name,
    }


def sampler(stop: dict, csv_path: Path):
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "gpu_index", "mem_used_mb", "mem_free_mb", "util_pct"])
        while not stop.get("stop"):
            try:
                out = subprocess.check_output(
                    ["nvidia-smi",
                     "--query-gpu=index,memory.used,memory.free,utilization.gpu",
                     "--format=csv,noheader,nounits"],
                    text=True, timeout=5,
                )
                ts = datetime.now().isoformat(timespec="milliseconds")
                for line in out.strip().splitlines():
                    w.writerow([ts, *(p.strip() for p in line.split(","))])
                f.flush()
            except Exception as e:
                w.writerow([datetime.now().isoformat(), "ERR", str(e), "", ""])
            time.sleep(1.0)


def run_scenario(name: str, snippets: list, run_dir: Path, parallel: bool) -> dict:
    d = run_dir / name
    d.mkdir(parents=True, exist_ok=True)
    stop = {"stop": False}
    with ThreadPoolExecutor(max_workers=1) as sp:
        sp.submit(sampler, stop, d / "nvidia_smi.csv")
        t0 = time.time()
        if parallel:
            with ThreadPoolExecutor(max_workers=len(snippets)) as pool:
                futs = [pool.submit(launch, s, d, f"lichen{i}") for i, s in enumerate(snippets)]
                results = [f.result() for f in as_completed(futs)]
        else:
            results = [launch(s, d, f"lichen{i}") for i, s in enumerate(snippets)]
        wall = round(time.time() - t0, 2)
        stop["stop"] = True
        time.sleep(1.2)
    return {"scenario": name, "wall": wall, "jobs": results}


def main(include_filtering: bool):
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out = ROOT / "benchmarks" / "gpu_concurrency" / f"results_lichen_{ts}"
    out.mkdir(parents=True, exist_ok=True)
    print(f"[lichen-bench] writing to {out}")

    configs = [("n10", 10, None)]
    if include_filtering:
        configs.append(("n10_humatch", 10, ["Humatch"]))

    all_results = {}
    for cfg_name, n, filt in configs:
        snip = call(n, filt)

        # serial baseline (one at a time)
        serial_runs = []
        for trial in range(TRIALS):
            tag = f"{cfg_name}_serial_trial{trial+1}"
            print(f"[lichen-bench] {tag}...")
            r = run_scenario(tag, [snip], out, parallel=False)
            print(f"[lichen-bench]   wall={r['wall']}s durations={[j['duration'] for j in r['jobs']]}")
            serial_runs.append(r)

        # parallel collision (2x at once)
        parallel_runs = []
        for trial in range(TRIALS):
            tag = f"{cfg_name}_parallel_trial{trial+1}"
            print(f"[lichen-bench] {tag}...")
            r = run_scenario(tag, [snip, snip], out, parallel=True)
            print(f"[lichen-bench]   wall={r['wall']}s durations={[j['duration'] for j in r['jobs']]}")
            parallel_runs.append(r)

        all_results[cfg_name] = {"serial": serial_runs, "parallel": parallel_runs}

    (out / "results.json").write_text(json.dumps(all_results, indent=2))
    write_report(out, all_results)
    print(f"[lichen-bench] done. report: {out / 'report_lichen.md'}")


def write_report(out: Path, results: dict):
    lines = ["# LICHEN concurrency benchmark", "",
             f"Generated: {datetime.now().isoformat()}", ""]
    for cfg, data in results.items():
        serial_durs = [j["duration"] for r in data["serial"] for j in r["jobs"] if j["ok"]]
        parallel_durs = [j["duration"] for r in data["parallel"] for j in r["jobs"] if j["ok"]]
        if not serial_durs:
            lines += [f"## {cfg}", "", "No successful serial runs — inconclusive.", ""]
            continue
        serial_mean = sum(serial_durs) / len(serial_durs)
        parallel_mean = sum(parallel_durs) / len(parallel_durs) if parallel_durs else None
        slowdown = (parallel_mean / serial_mean) if parallel_mean else None
        lines += [
            f"## {cfg}", "",
            f"- Serial mean per call: **{serial_mean:.1f}s** (n={len(serial_durs)})",
        ]
        if parallel_mean is not None:
            lines.append(f"- Parallel mean per call: **{parallel_mean:.1f}s** (n={len(parallel_durs)})")
            lines.append(f"- **Slowdown factor: {slowdown:.2f}x**")
        else:
            lines.append("- Parallel calls all failed.")
        lines += [
            "",
            "| trial | mode | wall (s) | per-job durations | all OK? |",
            "|---|---|---|---|---|",
        ]
        for r in data["serial"]:
            durs = ", ".join(f"{j['duration']}s" for j in r["jobs"])
            lines.append(f"| {r['scenario']} | serial | {r['wall']} | {durs} | {all(j['ok'] for j in r['jobs'])} |")
        for r in data["parallel"]:
            durs = ", ".join(f"{j['duration']}s" for j in r["jobs"])
            lines.append(f"| {r['scenario']} | parallel | {r['wall']} | {durs} | {all(j['ok'] for j in r['jobs'])} |")
        lines.append("")

    lines += [
        "## Decision",
        "",
        "- Slowdown < 1.3x → LICHEN warning in abagent_reference.md can be removed.",
        "- Slowdown 1.3x–3x → soften warning (mention contention, don't forbid).",
        "- Slowdown > 3x → keep warning as-is (or add a LICHEN-only lock).",
    ]
    (out / "report_lichen.md").write_text("\n".join(lines))


if __name__ == "__main__":
    include_filtering = "--with-filtering" in sys.argv
    main(include_filtering)
