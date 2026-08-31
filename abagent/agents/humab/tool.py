"""Hu-mAb (Marks et al., 2021) — humanness scoring / humanization.

Runs inside the SAbBox singularity image (same container as TAP), bind-mounting
on-disk Random-Forest models into the package's dat/ directory since the
container ships without them.
"""

import json
import os
import re
import subprocess
from pathlib import Path

import uuid

from abagent.core.env import HUMAB_DAT_IN_CONTAINER, HUMAB_MODELS_DIR, TAP_SINGULARITY_IMAGE
from abagent.core.numbering import _run_anarci_and_parse


def _parse_humab_scores_txt(path: str) -> dict:
    """Parse a Hu-mAb '<name>.scores.<chain>.txt' file.

    File format (fixed columns):
        V-gene    Score     Threshold Classification
        hv1       0.000     0.725     NOT HUMAN
        ...
    Returns per-V-gene scores plus a chain-level summary. A chain is considered
    human by Hu-mAb if ANY V-gene score meets its threshold; the reported
    best V-gene is the one with the largest (score - threshold) margin.
    """
    scores = {}
    with open(path) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) < 4 or parts[0].lower() == "v-gene":
                continue
            vgene = parts[0]
            try:
                score = float(parts[1])
                threshold = float(parts[2])
            except ValueError:
                continue
            classification = " ".join(parts[3:]).upper()
            scores[vgene] = {
                "score": score,
                "threshold": threshold,
                "human": classification == "HUMAN",
                "margin": round(score - threshold, 4),
            }

    if not scores:
        return {"scores": {}, "is_human": None, "best_vgene": None,
                "best_score": None, "best_margin": None}

    best_vgene = max(scores, key=lambda v: scores[v]["margin"])
    return {
        "scores": scores,
        "is_human": any(v["human"] for v in scores.values()),
        "best_vgene": best_vgene,
        "best_score": scores[best_vgene]["score"],
        "best_threshold": scores[best_vgene]["threshold"],
        "best_margin": scores[best_vgene]["margin"],
    }


def _humab_light_family(light_seq: str) -> str:
    """Return the correct Hu-mAb RF family prefix ('k' kappa / 'l' lambda) for a
    light chain, decided by ANARCI germline (chain_type K/L).

    Hu-mAb's own score path (humanisation.py `score()`, in the SAbBox container)
    reads its kappa/lambda classifier with an INVERTED test relative to its
    humanisation path — so a kappa light gets scored against lambda models and
    scores artificially low. We sidestep that classifier entirely and decide the
    family from ANARCI, which distinguishes K from L reliably. Defaults to kappa
    when the chain type is indeterminate.
    """
    try:
        parsed = _run_anarci_and_parse(light_seq, assign_germline=True)
        if parsed.get("success") and parsed.get("chain_type") == "L":
            return "l"
    except Exception:
        pass
    return "k"


# Runs INSIDE the SAbBox container. Scores a chain against an explicit set of RF
# models using Hu-mAb's own scoring function, bypassing the container score
# path's inverted kappa/lambda classifier. Config is read from a JSON file the
# wrapper writes into the bound /output dir; results are written in the same
# fixed-column format `_parse_humab_scores_txt` expects.
_HUMAB_DIRECT_SCORE_SCRIPT = r'''
import sys, json
import anarci
sys.path.insert(0, "/sabdab-sabpred/code/lib/python")
from humab.humanisation import score_humanness, load_rf, RF_THRESHOLDS, RF_LIST

cfg = json.load(open("/output/_humab_score_cfg.json"))

def models_for(family, forced):
    if forced:
        return [forced]
    return [rf for rf in RF_LIST if rf.startswith(family)]

def score_chain(seq, models):
    numbered_sequence, chain_type = anarci.number(seq)
    numbered_sequence = [r for r in numbered_sequence if r[1] != "-"]
    lines = ["V-gene\tScore\tThreshold\tClassification"]
    for v_gene in models:
        rf_model = load_rf(v_gene)
        s = float(score_humanness(numbered_sequence, rf_model))
        thr = float(RF_THRESHOLDS[v_gene])
        cls = "HUMAN" if s >= thr else "NOT HUMAN"
        lines.append("%s\t%.4f\t%.4f\t%s" % (v_gene, s, thr, cls))
    return "\n".join(lines) + "\n"

name = cfg["name"]
if cfg.get("heavy"):
    m = models_for("h", cfg.get("vgene_h"))
    open("/output/%s.scores.heavy.txt" % name, "w").write(score_chain(cfg["heavy"], m))
if cfg.get("light"):
    m = models_for(cfg["light_family"], cfg.get("vgene_l"))
    open("/output/%s.scores.light.txt" % name, "w").write(score_chain(cfg["light"], m))
'''


def execute_run_humab(heavy: str = None, light: str = None, name: str = "humab",
                      score_only: bool = True, vgene_h: str = None, vgene_l: str = None,
                      threshold_h: float = None, threshold_l: float = None) -> dict:
    """Execute Hu-mAb (Marks et al., 2021) humanness scoring / humanisation.

    Runs the Hu-mAb CLI inside the SAbBox singularity image (same container as
    TAP), bind-mounting the on-disk Random-Forest models into the package's
    dat/ directory.

    score_only=True (default): return per-V-gene humanness scores + thresholds +
        classification for each supplied chain. This is the humanness CHECK used
        alongside humatch_classify in Step 2.
    score_only=False: run the full iterative humanisation and return the
        humanised heavy/light sequences plus mutation counts.

    Modes:
        heavy and/or light may be supplied; at least one is required.
        vgene_h / vgene_l force a target V-gene RF model (else Hu-mAb picks the
        best-scoring V-gene). threshold_h / threshold_l override the humanised
        score threshold (humanise mode only).
    """
    if not heavy and not light:
        return {"success": False, "error": "Provide at least one of heavy / light"}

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
        return {"success": False, "error": f"SAbBox Singularity image not found at {TAP_SINGULARITY_IMAGE}"}
    if not os.path.isdir(HUMAB_MODELS_DIR):
        return {"success": False, "error": f"Hu-mAb models directory not found at {HUMAB_MODELS_DIR}"}
    if not os.path.exists(os.path.join(HUMAB_MODELS_DIR, "hv1.pkl")):
        return {"success": False, "error": f"Hu-mAb RF models (e.g. hv1.pkl) missing in {HUMAB_MODELS_DIR}"}

    # Sanitise the run name so it can't escape the output dir.
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", name) or "humab"

    try:
        from datetime import datetime
        output_path = Path(f"humab_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}")
        output_path.mkdir(exist_ok=True, parents=True)

        bind_args = [
            "--bind", f"{os.path.abspath(HUMAB_MODELS_DIR)}:{HUMAB_DAT_IN_CONTAINER}:ro",
            "--bind", f"{output_path.absolute()}:/output",
        ]

        if score_only:
            # Hu-mAb's own score path routes light chains via a kappa/lambda
            # classifier whose test is INVERTED in this container build, so kappa
            # lights get scored against lambda models (see lessons.json). Decide
            # the family ourselves from ANARCI and score against the correct RF
            # models directly, bypassing that classifier.
            light_family = _humab_light_family(light) if light else "k"
            cfg = {
                "heavy": heavy, "light": light, "light_family": light_family,
                "vgene_h": vgene_h, "vgene_l": vgene_l, "name": safe_name,
            }
            (output_path / "_humab_score_cfg.json").write_text(json.dumps(cfg))
            (output_path / "_humab_score_direct.py").write_text(_HUMAB_DIRECT_SCORE_SCRIPT)

            timeout = 180
            result = subprocess.run(
                ["singularity", "exec", "--nv", "--containall"] + bind_args
                + [TAP_SINGULARITY_IMAGE, "python", "/output/_humab_score_direct.py"],
                capture_output=True, text=True, timeout=timeout, env=sing_env,
            )
            if result.returncode != 0:
                return {"success": False, "error": result.stderr, "stdout": result.stdout}

            out = {
                "success": True,
                "mode": "score",
                "output_dir": str(output_path.absolute()),
                "output_files": [str(f) for f in output_path.glob("*")],
            }
            if heavy:
                hp = output_path / f"{safe_name}.scores.heavy.txt"
                out["heavy"] = _parse_humab_scores_txt(str(hp)) if hp.exists() else {"error": "score file not produced"}
            if light:
                out["light_family"] = light_family
                lp = output_path / f"{safe_name}.scores.light.txt"
                out["light"] = _parse_humab_scores_txt(str(lp)) if lp.exists() else {"error": "score file not produced"}
            return out

        # ---- Humanisation path (score_only=False) ----
        # Uses the Hu-mAb CLI directly. Its humanisation code reads the
        # kappa/lambda classifier with the CORRECT convention, so no bypass needed.
        humab_args = ["Hu-mAb", "--name", safe_name, "--output", "/output"]
        if heavy:
            humab_args += ["--h_seq", heavy]
        if light:
            humab_args += ["--l_seq", light]
        if vgene_h:
            humab_args += ["--vgene_h", vgene_h]
        if vgene_l:
            humab_args += ["--vgene_l", vgene_l]
        if threshold_h is not None:
            humab_args += ["--threshold_h", str(threshold_h)]
        if threshold_l is not None:
            humab_args += ["--threshold_l", str(threshold_l)]

        # Humanisation iterates residue-by-residue and can take several minutes
        # on heavily non-human inputs.
        timeout = 1800

        result = subprocess.run(
            ["singularity", "exec", "--nv", "--containall"] + bind_args + [TAP_SINGULARITY_IMAGE] + humab_args,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=sing_env,
        )

        if result.returncode != 0:
            return {"success": False, "error": result.stderr, "stdout": result.stdout}

        output_files = [str(f) for f in output_path.glob("*")]
        out = {
            "success": True,
            "mode": "humanise",
            "output_dir": str(output_path.absolute()),
            "output_files": output_files,
        }

        # Humanised sequences are printed to stdout; the .txt files hold the
        # full mutation report and are returned as artifacts.
        for chain_key, label, orig in (("humanised_heavy", "heavy", heavy),
                                       ("humanised_light", "light", light)):
            if not orig:
                continue
            m = re.search(rf"Humanised sequence \({label} chain\):\s*([A-Z]+)", result.stdout)
            seq = m.group(1) if m else None
            out[chain_key] = seq
            mut_key = "mutations_h" if label == "heavy" else "mutations_l"
            if seq and len(seq) == len(orig):
                out[mut_key] = sum(1 for a, b in zip(orig, seq) if a != b)
            else:
                out[mut_key] = None

        return out

    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Timeout - Hu-mAb exceeded {timeout}s"}
    except Exception as e:
        return {"success": False, "error": str(e)}
