"""TAP (Therapeutic Antibody Profiler) — developability analysis.

Runs inside the SAbBox singularity container.
"""

import json
import os
import subprocess
import uuid
from pathlib import Path

from abagent.core.env import TAP_SINGULARITY_IMAGE


def execute_run_tap(heavy: str = None, light: str = None, ncores: int = None, antibodies: list = None) -> dict:
    """Execute TAP (Therapeutic Antibody Profiler) developability analysis.

    Single mode: pass heavy + light.
    Batch mode: pass antibodies=[{"name": str, "heavy": str, "light": str}, ...].
    """
    sing_env = os.environ.copy()
    if os.path.isdir("/opt/host-libs"):
        sing_env["LD_LIBRARY_PATH"] = "/opt/host-libs:" + sing_env.get("LD_LIBRARY_PATH", "")

    try:
        result = subprocess.run(["singularity", "--version"], capture_output=True, text=True, timeout=10, env=sing_env)
        if result.returncode != 0:
            return {"success": False, "error": f"Singularity not available: {result.stderr}"}
    except FileNotFoundError:
        return {"success": False, "error": "Singularity not installed"}
    except Exception as e:
        return {"success": False, "error": f"Singularity check failed: {e}"}

    if not os.path.exists(TAP_SINGULARITY_IMAGE):
        return {"success": False, "error": f"TAP Singularity image not found at {TAP_SINGULARITY_IMAGE}"}

    batch_mode = antibodies is not None
    if batch_mode:
        if not isinstance(antibodies, list) or not antibodies:
            return {"success": False, "error": "antibodies must be a non-empty list of {name, heavy, light} dicts"}
        seen_names = set()
        for i, ab in enumerate(antibodies):
            if not isinstance(ab, dict) or not all(k in ab for k in ("name", "heavy", "light")):
                return {"success": False, "error": f"antibodies[{i}] missing name/heavy/light"}
            if ab["name"] in seen_names:
                return {"success": False, "error": f"duplicate antibody name: {ab['name']}"}
            seen_names.add(ab["name"])
    else:
        if not heavy or not light:
            return {"success": False, "error": "Provide either (heavy, light) or antibodies=[...]"}

    try:
        from datetime import datetime
        output_path = Path(f"tap_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}")
        output_path.mkdir(exist_ok=True, parents=True)

        if ncores is None:
            ncores = min(os.cpu_count() or 4, 4)

        bind_args = ["--bind", f"{output_path.absolute()}:/output"]
        tap_args = ["TAP", "--ncores", str(ncores), "--output", "/output"]

        if batch_mode:
            fasta_path = output_path / "tap_input.fasta"
            with open(fasta_path, "w") as fh:
                for ab in antibodies:
                    fh.write(f">{ab['name']}\n{ab['heavy']}/{ab['light']}\n")
            bind_args += ["--bind", f"{fasta_path.absolute()}:/input.fasta:ro"]
            tap_args += ["--file", "/input.fasta"]
            timeout = max(300, 120 * len(antibodies))
        else:
            tap_args += ["--seq", f"{heavy}/{light}"]
            timeout = 300

        result = subprocess.run(
            ["singularity", "exec", "--nv", "--containall"] + bind_args + [TAP_SINGULARITY_IMAGE] + tap_args,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=sing_env,
        )

        if result.returncode != 0:
            return {"success": False, "error": result.stderr, "stdout": result.stdout}

        output_files = list(output_path.glob("*"))

        tap_results = {}
        if batch_mode:
            multi = output_path / "TAP_Results_Multientry.json"
            if multi.exists():
                with open(multi) as jf:
                    tap_results = json.load(jf)
        else:
            for f in output_files:
                if f.suffix == ".json" and f.name.startswith("TAP_Results_"):
                    with open(f) as jf:
                        tap_results = json.load(jf)
                    break

        return {
            "success": True,
            "output_dir": str(output_path.absolute()),
            "output_files": [str(f) for f in output_files],
            "tap_results": tap_results if tap_results else "Results saved in output directory",
        }

    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Timeout - TAP analysis exceeded {timeout}s"}
    except Exception as e:
        return {"success": False, "error": str(e)}
