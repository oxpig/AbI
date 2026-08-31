"""Humatch — CNN-based humanness classification and humanization.

Shells out to the Humatch-classify / Humatch-humanise CLIs via wrapper.py
(a sibling script that configures TensorFlow memory growth before dispatch).
"""

import os
import subprocess
import sys
import uuid

from abagent.core.env import REPO_ROOT

HUMATCH_WRAPPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wrapper.py")


def execute_humatch_classify(heavy: str = None, light: str = None, csv_file: str = None,
                             heavy_col: str = "heavy", light_col: str = "light",
                             name_col: str = None) -> dict:
    """Execute Humatch-classify to score humanness. Supports single or batch mode."""
    python_exe = sys.executable
    venv_bin = os.path.dirname(python_exe)
    humatch_classify = os.path.join(venv_bin, "Humatch-classify")

    if not os.path.exists(humatch_classify):
        return {"success": False, "error": f"Humatch-classify not found at {humatch_classify}"}

    try:
        # Batch mode: CSV file input
        if csv_file:
            if not os.path.exists(csv_file):
                return {"success": False, "error": f"CSV file not found: {csv_file}"}

            import time
            from datetime import datetime
            output_csv = f"humatch_classify_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.csv"

            cmd = [python_exe, HUMATCH_WRAPPER, "classify", "-i", csv_file, "--vh_col", heavy_col, "--vl_col", light_col, "-o", output_csv]

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

            if result.returncode != 0:
                return {"success": False, "error": result.stderr}

            # Parse results from output CSV
            # Batch output has: VH, VL, hv1-hv7, lv1-lv10, kv1-kv7, CNN_P
            # CNN_H = max(hv1..hv7), CNN_L = max(kv1..kv7, lv1..lv10)
            # CNN_P is directly in the output
            try:
                import csv
                results = []
                with open(output_csv, 'r') as f:
                    reader = csv.DictReader(f)
                    fieldnames = reader.fieldnames or []

                    # Identify V-gene score columns
                    hv_cols = [c for c in fieldnames if c.startswith('hv') and c[2:].isdigit()]
                    kv_cols = [c for c in fieldnames if c.startswith('kv') and c[2:].isdigit()]
                    lv_cols = [c for c in fieldnames if c.startswith('lv') and c[2:].isdigit()]
                    light_cols = kv_cols + lv_cols

                    for row in reader:
                        # CNN_P is directly available
                        try:
                            cnn_p = float(row.get("CNN_P", 0))
                        except (ValueError, TypeError):
                            cnn_p = 0.0

                        # Batch CSV has no CNN_H/CNN_L column, only per-V-gene scores.
                        # Take the best-scoring gene per chain and keep its name — that
                        # is what single mode reports as "hv:" / "lv:".
                        def _best(cols):
                            vals = []
                            for col in cols:
                                try:
                                    vals.append((col, float(row.get(col, 0))))
                                except (ValueError, TypeError):
                                    pass
                            return max(vals, key=lambda cv: cv[1]) if vals else (None, 0.0)

                        v_gene_h, cnn_h = _best(hv_cols)
                        v_gene_l, cnn_l = _best(light_cols)

                        entry = {
                            "cnn_h": round(cnn_h, 3),
                            "cnn_l": round(cnn_l, 3),
                            "cnn_p": round(cnn_p, 6),
                            "v_gene_h": v_gene_h,
                            "v_gene_l": v_gene_l
                        }
                        if name_col and name_col in row:
                            entry["name"] = row[name_col]
                        results.append(entry)

                return {
                    "success": True,
                    "mode": "batch",
                    "count": len(results),
                    "output_file": output_csv,
                    "results": results
                }
            except Exception as e:
                return {"success": True, "mode": "batch", "output_file": output_csv,
                        "note": f"Results saved but parsing failed: {e}"}

        # Single mode: direct sequences
        elif heavy and light:
            result = subprocess.run(
                [python_exe, HUMATCH_WRAPPER, "classify", "-H", heavy, "-L", light, "-s"],
                capture_output=True,
                text=True,
                timeout=300
            )

            if result.returncode != 0:
                return {"success": False, "error": result.stderr}

            # Parse scores from output
            scores = {"mode": "single"}
            for line in result.stdout.split('\n'):
                # Humatch also prints the top-scoring V-gene per chain ("hv: hv3").
                # These feed humatch_humanise's target_gene_H / target_gene_L.
                if line.strip().startswith("hv:"):
                    scores["v_gene_h"] = line.split("hv:")[1].strip().split()[0]
                if line.strip().startswith("lv:"):
                    scores["v_gene_l"] = line.split("lv:")[1].strip().split()[0]
                if "CNN_H:" in line:
                    scores["cnn_h"] = float(line.split("CNN_H:")[1].strip().split()[0])
                if "CNN_L:" in line:
                    scores["cnn_l"] = float(line.split("CNN_L:")[1].strip().split()[0])
                if "CNN_P:" in line:
                    scores["cnn_p"] = float(line.split("CNN_P:")[1].strip().split()[0])

            if "cnn_p" not in scores:
                return {"success": False, "error": "Could not parse scores from output", "raw_output": result.stdout}

            scores["success"] = True
            return scores

        else:
            return {"success": False, "error": "Must provide either (heavy + light) or csv_file"}

    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Timeout - Humatch-classify took too long"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def execute_humatch_humanise(heavy: str = None, light: str = None, csv_file: str = None,
                              heavy_col: str = "heavy", light_col: str = "light",
                              output_file: str = None,
                              target_gene_H: str = None, target_gene_L: str = None) -> dict:
    """Execute Humatch-humanise to humanize sequences. Supports single or batch mode.

    target_gene_H: target V-gene family for heavy chain (e.g. 'hv1', 'hv3', 'hv4')
    target_gene_L: target V-gene family for light chain (e.g. 'kv1', 'kv3', 'lv1', 'lv3')
    """
    python_exe = sys.executable
    venv_bin = os.path.dirname(python_exe)
    humatch_humanise = os.path.join(venv_bin, "Humatch-humanise")

    if not os.path.exists(humatch_humanise):
        return {"success": False, "error": f"Humatch-humanise not found at {humatch_humanise}"}

    # Build custom config if target genes specified
    config_file = None
    if target_gene_H or target_gene_L:
        import yaml
        import tempfile
        default_config_path = os.path.join(str(REPO_ROOT), "venv", "lib", "python3.10",
                                           "site-packages", "Humatch", "configs", "default.yaml")
        # Try finding default config via package location
        if not os.path.exists(default_config_path):
            try:
                import importlib
                spec = importlib.util.find_spec("Humatch")
                if spec and spec.origin:
                    pkg_dir = os.path.dirname(spec.origin)
                    default_config_path = os.path.join(pkg_dir, "configs", "default.yaml")
            except Exception:
                pass

        if os.path.exists(default_config_path):
            with open(default_config_path) as f:
                config = yaml.safe_load(f)
        else:
            config = {
                "max_edit": 60, "noise": 0.01, "num_cpus": 16,
                "GL_target_score_H": 0.40, "GL_allow_CDR_mutations_H": False,
                "GL_fixed_imgt_positions_H": [], "CNN_target_score_H": 0.95,
                "CNN_allow_CDR_mutations_H": False, "CNN_fixed_imgt_positions_H": [],
                "GL_target_score_L": 0.40, "GL_allow_CDR_mutations_L": False,
                "GL_fixed_imgt_positions_L": [], "CNN_target_score_L": 0.95,
                "CNN_allow_CDR_mutations_L": False, "CNN_fixed_imgt_positions_L": [],
                "CNN_target_score_P": 0.95,
            }

        if target_gene_H:
            config["target_gene_H"] = target_gene_H
        if target_gene_L:
            config["target_gene_L"] = target_gene_L

        fd, config_file = tempfile.mkstemp(suffix=".yaml", prefix="humatch_config_")
        with os.fdopen(fd, 'w') as f:
            yaml.dump(config, f)

    try:
        # Batch mode: CSV file input
        if csv_file:
            if not os.path.exists(csv_file):
                return {"success": False, "error": f"CSV file not found: {csv_file}"}

            import time
            if not output_file:
                from datetime import datetime
                output_file = f"humatch_humanised_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.csv"

            cmd = [python_exe, HUMATCH_WRAPPER, "humanise", "-i", csv_file, "--vh_col", heavy_col, "--vl_col", light_col, "-o", output_file]
            if config_file:
                cmd.extend(["--config", config_file])

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=None)

            if config_file and os.path.exists(config_file):
                os.unlink(config_file)

            if result.returncode != 0:
                return {"success": False, "error": result.stderr}

            # Count results in output file
            try:
                import csv
                with open(output_file, 'r') as f:
                    reader = csv.DictReader(f)
                    count = sum(1 for _ in reader)

                return {
                    "success": True,
                    "mode": "batch",
                    "count": count,
                    "output_file": os.path.abspath(output_file),
                    "message": f"Humanized {count} antibodies. Results saved to {output_file}"
                }
            except Exception as e:
                return {"success": True, "mode": "batch", "output_file": os.path.abspath(output_file),
                        "note": f"Results saved but counting failed: {e}"}

        # Single mode: direct sequences
        elif heavy and light:
            cmd = [python_exe, HUMATCH_WRAPPER, "humanise", "-H", heavy, "-L", light]
            if config_file:
                cmd.extend(["--config", config_file])
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=None
            )

            if config_file and os.path.exists(config_file):
                os.unlink(config_file)

            if result.returncode != 0:
                return {"success": False, "error": result.stderr}

            lines = result.stdout.split('\n')
            h_seq, l_seq = None, None
            cnn_h, cnn_l, cnn_p, edits = None, None, None, None

            for line in lines:
                line_stripped = line.strip()
                # Extract humanized sequences (long uppercase strings)
                if h_seq is None and len(line_stripped) > 50 and line_stripped[0:1].isupper() and line_stripped.isalpha():
                    h_seq = line_stripped
                elif h_seq and l_seq is None and len(line_stripped) > 50 and line_stripped[0:1].isupper() and line_stripped.isalpha():
                    l_seq = line_stripped
                # Extract scores
                if "CNN_H:" in line:
                    cnn_h = float(line.split("CNN_H:")[1].strip().split()[0])
                if "CNN_L:" in line:
                    cnn_l = float(line.split("CNN_L:")[1].strip().split()[0])
                if "CNN_P:" in line:
                    cnn_p = float(line.split("CNN_P:")[1].strip().split()[0])
                if "Edit:" in line:
                    edits = int(line.split("Edit:")[1].strip().split()[0])

            if not h_seq or not l_seq:
                return {"success": False, "error": "Could not parse humanized sequences", "raw_output": result.stdout}

            return {
                "success": True,
                "mode": "single",
                "humanized_heavy": h_seq,
                "humanized_light": l_seq,
                "cnn_h": cnn_h,
                "cnn_l": cnn_l,
                "cnn_p": cnn_p,
                "edits": edits
            }

        else:
            return {"success": False, "error": "Must provide either (heavy + light) or csv_file"}

    except subprocess.TimeoutExpired:
        if config_file and os.path.exists(config_file):
            os.unlink(config_file)
        return {"success": False, "error": "Timeout - Humatch-humanise took too long"}
    except Exception as e:
        if config_file and os.path.exists(config_file):
            os.unlink(config_file)
        return {"success": False, "error": str(e)}
