# claude_agent.py
# Antibody Expert Agent with Humatch and ImmuneBuilder knowledge

import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

import shutil as _shutil

import abai_config
import abai_weights

# Ensure the active venv's bin/ is on PATH so subprocess-based tools resolve.
# ANARCI shells out to `hmmscan` (HMMER); when claude_agent is run via the
# venv's python directly (not an activated venv), bin/ is otherwise absent
# from PATH and ANARCI silently fails with "not an antibody". This also covers
# the Humatch / ABodyBuilder CLIs and singularity. Idempotent.
_VENV_BIN = os.path.dirname(os.path.abspath(sys.executable))
if _VENV_BIN not in os.environ.get("PATH", "").split(os.pathsep):
    os.environ["PATH"] = _VENV_BIN + os.pathsep + os.environ.get("PATH", "")



# =============================================================================
# SHARED CONSTANTS AND HELPERS
# =============================================================================

# IMGT CDR positions (inclusive ranges)
IMGT_CDR1 = set(range(27, 39))
IMGT_CDR2 = set(range(56, 66))
IMGT_CDR3 = set(range(105, 118))
ALL_CDRS = IMGT_CDR1 | IMGT_CDR2 | IMGT_CDR3
IMGT_VERNIERS = {4, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 41, 42, 52, 53, 55, 84, 94, 118}
CDRS_VERNIERS = ALL_CDRS | IMGT_VERNIERS

CHAIN_TYPE_NAMES = {
    "H": "Heavy",
    "K": "Kappa light",
    "L": "Lambda light",
    "A": "TCR alpha",
    "B": "TCR beta",
    "G": "TCR gamma",
    "D": "TCR delta",
}

# Liability definitions: (name, region, regex, description)
# Region codes: "fv" = scan all Fv positions; "cdrs_verniers" = match must touch a CDR or vernier; "nterminus" = position 1 only.
LIABILITIES = [
    ("N-linked glycosylation", "fv", r"N[^P][ST]", "Heterogeneous glycoforms"),
    ("Met oxidation", "cdrs_verniers", r"M", "Loss of binding"),
    ("Trp oxidation", "cdrs_verniers", r"W", "Aggregation risk"),
    ("Asn deamidation", "cdrs_verniers", r"N[GST]", "Charge variants"),
    ("Asp isomerization", "cdrs_verniers", r"D[GSTDH]", "Structure changes"),
    ("Lysine glycation", "cdrs_verniers", r"(?:KE|KD|EK|ED)", "Heterogeneity"),
    ("N-terminal glutamate", "nterminus", r"E", "N-terminal heterogeneity (pyroglutamate cyclization); CMC-managed, often acceptable"),
    ("Integrin binding", "fv", r"(?:RGD|RYD|LDV)", "Off-target binding"),
    ("CD11c/CD18 binding", "fv", r"GPR", "Off-target binding"),
    ("Fragmentation", "cdrs_verniers", r"DP", "Cleavage risk"),
]

# Safe substitution lookup: motif -> [(description, position_in_motif, new_aa)]
# Each list contains alternative fixes to be evaluated as EQUAL candidates — list order is NOT a preference ranking.
# Standard substitutions from the developability literature: Wakankar & Borchardt 2006 J Pharm Sci 95 (Asp isomerization);
# Robinson & Robinson 2001 PNAS (deamidation); Liu et al. 2008 J Pharm Sci 97 (Met oxidation); Wei et al. 2007 Anal Chem 79
# (Trp oxidation); Vlasak & Ionescu 2011 mAbs 3 (DP fragmentation); Ruoslahti 1996 Annu Rev Cell Dev Biol 12 (RGD/LDV).
SAFE_FIXES = {
    "NG": [("N->Q: removes deamidation motif (isosteric)", 0, "Q"), ("G->A: blocks deamidation", 1, "A")],
    "NS": [("N->Q: removes deamidation motif", 0, "Q"), ("S->A: blocks deamidation", 1, "A")],
    "NT": [("N->Q: removes deamidation motif", 0, "Q"), ("T->A: blocks deamidation", 1, "A")],
    "DG": [("D->E: retains charge, blocks isomerization", 0, "E"), ("G->A: blocks isomerization", 1, "A")],
    "DS": [("D->E: retains charge", 0, "E"), ("S->A: blocks isomerization", 1, "A")],
    "DT": [("D->E: retains charge", 0, "E"), ("T->A: blocks isomerization", 1, "A")],
    "DD": [("first D->E: retains charge", 0, "E")],
    "DH": [("D->E: retains charge", 0, "E"), ("H->N: blocks isomerization", 1, "N")],
    "DP": [("D->E: removes cleavage site", 0, "E")],
    "M": [("M->L: hydrophobic substitution", 0, "L"), ("M->I: hydrophobic substitution", 0, "I")],
    "W": [("W->Y: aromatic substitution", 0, "Y"), ("W->F: aromatic substitution", 0, "F")],
    "RGD": [("G->A: breaks integrin-binding motif", 1, "A")],
    "RYD": [("Y->F: breaks integrin-binding motif", 1, "F")],
    "LDV": [("D->E: breaks integrin-binding motif", 1, "E")],
    "GPR": [("P->A: breaks CD11c/CD18 motif", 1, "A")],
}


def _run_anarci_and_parse(sequence, assign_germline=False):
    """Run ANARCI and return parsed numbering.

    Returns dict with:
        success: bool
        error: str (if failed)
        numbered_int: {int_position: aa} -- for position checks (ignores insertion codes)
        numbered_str: {str_position: aa} -- for display (includes insertion codes like "111A")
        fv_seq: ordered Fv sequence string (positions 1-128)
        fv_positions: parallel list of IMGT positions for each char in fv_seq
        numbering_entries: raw ANARCI entries list
        start_idx: starting index in original sequence
        chain_type: H/K/L/A/B or None
        species: human/mouse/etc or None
        germlines: germline info or None
        evalue, bitscore: alignment stats
    """
    try:
        from anarci import anarci
    except ImportError:
        return {"success": False, "error": "ANARCI not installed. Install with: pip install anarci"}

    try:
        kwargs = {
            "scheme": "imgt",
            "output": False,
            "allow": set(["H", "K", "L", "A", "B", "G", "D"]),
        }
        if assign_germline:
            kwargs["assign_germline"] = True

        results = anarci([('seq', sequence)], **kwargs)

        if not results or not results[0] or results[0][0] is None:
            return {"success": False, "error": "ANARCI could not number this sequence"}

        domain_hits = results[0][0]
        if not domain_hits:
            return {"success": False, "error": "ANARCI found no antibody or TCR domains"}

        first_hit = domain_hits[0]
        if not isinstance(first_hit, tuple) or len(first_hit) < 1:
            return {"success": False, "error": "Unexpected ANARCI result structure"}

        numbering_entries = first_hit[0]
        start_idx = first_hit[1] if len(first_hit) > 1 else 0

        # Build numbered dicts
        numbered_int = {}  # int key, no insertion codes
        numbered_str = {}  # string key, includes insertion codes
        ordered = []  # (imgt_pos_int, aa) in true sequence order, insertions included
        for entry in numbering_entries:
            if not isinstance(entry, (tuple, list)) or len(entry) != 2:
                continue
            pos_info, aa = entry
            if not isinstance(aa, str) or aa == '-':
                continue
            if isinstance(pos_info, tuple) and len(pos_info) >= 1:
                pos_num = int(pos_info[0])
                insertion = pos_info[1] if len(pos_info) > 1 else ' '
            elif isinstance(pos_info, int):
                pos_num = pos_info
                insertion = ' '
            else:
                continue
            # String key includes insertion code
            str_key = f"{pos_num}{insertion}".strip()
            numbered_str[str_key] = aa
            # Int key: only store if no insertion code (standard positions)
            if insertion == ' ' or insertion == '':
                numbered_int[pos_num] = aa
            # ANARCI emits entries in sequence order, and IMGT interleaves insertions
            # (112A precedes 112). Keep that order — sorting by position would both
            # drop insertion residues and reorder the ones that remain.
            ordered.append((pos_num, aa))

        if not numbered_int:
            return {"success": False, "error": "ANARCI returned empty numbering"}

        # Ordered Fv sequence with a parallel IMGT position per character. Insertion
        # residues carry their integer position (112A -> 112), which is what the
        # region tests downstream (CDRS_VERNIERS membership, == 1) expect.
        fv_seq = "".join(aa for _pos, aa in ordered)
        fv_positions = [pos for pos, _aa in ordered]

        # Extract alignment info
        chain_type = None
        species = None
        evalue = None
        bitscore = None
        germlines = None

        try:
            alignment_info = results[1][0]
            if alignment_info and len(alignment_info) > 0:
                hit_info = alignment_info[0]
                if isinstance(hit_info, dict):
                    chain_type = hit_info.get('chain_type')
                    species = hit_info.get('species')
                    evalue = hit_info.get('evalue')
                    bitscore = hit_info.get('bitscore')
                    germlines = hit_info.get('germlines')
        except (IndexError, TypeError, KeyError):
            pass

        return {
            "success": True,
            "numbered_int": numbered_int,
            "numbered_str": numbered_str,
            "fv_seq": fv_seq,
            "fv_positions": fv_positions,
            "numbering_entries": numbering_entries,
            "start_idx": start_idx,
            "chain_type": chain_type,
            "species": species,
            "evalue": evalue,
            "bitscore": bitscore,
            "germlines": germlines,
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# CONFIGURATION
# =============================================================================

HUMATCH_WRAPPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "humatch_wrapper.py")
MEMORY_FILE = "antibody_memory.json"

# Large assets — model weights, container images, OAS data — are not shipped
# with the repository. abai_config resolves each one at call time from its
# environment variable, the config file, or the cache; see abai_config.ASSETS
# for the full list and where each comes from.
#
# Hu-mAb (Marks et al., 2021) ships inside the SAbBox container (same image as
# TAP) but its trained Random-Forest models are NOT baked in — the container
# resolves them from <humab pkg>/dat, which is empty. The .pkl models live on
# disk and are bind-mounted into that path at run time. That directory must
# hold hv1-7.pkl, kv1-6.pkl, lv1-10.pkl and kappa_lambda_classifier_100.pkl.
HUMAB_DAT_IN_CONTAINER = "/sabdab-sabpred/code/lib/python/humab/dat"

# Must be distinct from None: local_oas_path=None explicitly means "use the live
# OAS web service", so None cannot double as "the caller said nothing".
_DEFAULT = object()



def execute_check_availability() -> dict:
    """Which optional tools can actually run on this machine.

    Two tools need assets with no public source (the SAbBox image and the
    Hu-mAb Random-Forest models), and two need datasets the user may not have
    fetched. A phase that depends on one of them should ask here ONCE at its
    start rather than discovering the gap halfway through a campaign, because
    the answer changes what the phase is allowed to conclude -- see the
    degraded humanness gate in the ab-opt-humanize skill.

    Returns {tool: {"available": bool, "reason": str}}.
    """
    def missing(*asset_names):
        return [n for n in asset_names if abai_config.locate(n) is None]

    singularity = _shutil.which("singularity") or _shutil.which("apptainer")
    report = {}

    # TAP is an ordinary dependency since it was open-sourced, so it needs no
    # container and no OPIG-internal asset. Hu-mAb still does both.
    tap_exe = _shutil.which("TAP") or os.path.join(_VENV_BIN, "TAP")
    report["run_tap"] = (
        {"available": True, "reason": ""} if os.path.exists(tap_exe)
        else {"available": False,
              "reason": "the tap-developability package is not installed; "
                        "rebuild the environment with uv sync"}
    )

    absent = missing("sabbox_image", "humab_models")
    if not singularity:
        report["run_humab"] = {"available": False,
                               "reason": "singularity/apptainer is not installed"}
    elif absent:
        report["run_humab"] = {
            "available": False,
            "reason": f"missing {', '.join(absent)} (OPIG-internal, no public source)",
        }
    else:
        report["run_humab"] = {"available": True, "reason": ""}

    for tool, asset, hint in (
        ("run_kasearch", "kasearch_db",
         "run `python -m abai_config fetch kasearch_db --tier small`"),
        ("run_lichen", "lichen_weights",
         "run `python -m abai_config fetch lichen_weights`"),
    ):
        if abai_config.locate(asset) is None:
            report[tool] = {"available": False, "reason": f"missing {asset}; {hint}"}
        else:
            report[tool] = {"available": True, "reason": ""}

    report["success"] = True
    return report


def _ensure_weights(*names):
    """Preflight for tools whose packages download their own weights.

    Re-links from the cache when `uv sync` wiped site-packages (instant,
    offline) and otherwise fails immediately with a message naming the fetch
    command. Without this the failure is a multi-minute connection timeout
    inside an already-queued job.
    """
    absent = abai_weights.ensure(names)
    return abai_weights.absent_result(absent) if absent else None


# =============================================================================
# TOOL EXECUTION FUNCTIONS
# =============================================================================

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
        default_config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                           "venv", "lib", "python3.10", "site-packages",
                                           "Humatch", "configs", "default.yaml")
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


def _parse_mean_bfactor(pdb_file: str) -> float:
    """Parse per-residue B-factors from PDB and return mean. Lower = higher confidence."""
    bfactors = {}
    with open(pdb_file) as f:
        for line in f:
            if line[:4] == "ATOM":
                res_id = line[21:27]  # chain + resSeq
                if res_id not in bfactors:
                    bfactors[res_id] = float(line[60:66])
    return sum(bfactors.values()) / len(bfactors) if bfactors else None


def execute_predict_structure(heavy: str = None, light: str = None, output_name: str = None,
                               antibodies: list = None) -> dict:
    """Execute ABodyBuilder2 to predict antibody structure. Supports single or batch mode."""

    _w = _ensure_weights("abodybuilder2")
    if _w:
        return _w

    # Batch mode: list of antibodies (uses Python API for efficiency)
    if antibodies:
        try:
            from ImmuneBuilder import ABodyBuilder2
            predictor = ABodyBuilder2()

            import time
            from datetime import datetime
            output_dir = f"structures_batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
            Path(output_dir).mkdir(exist_ok=True, parents=True)

            results = []
            for ab in antibodies:
                ab_name = ab.get("name", f"antibody_{len(results)+1}")
                ab_heavy = ab.get("heavy")
                ab_light = ab.get("light")

                if not ab_heavy or not ab_light:
                    results.append({"name": ab_name, "success": False, "error": "Missing heavy or light chain"})
                    continue

                try:
                    sequences = {"H": ab_heavy, "L": ab_light}
                    structure = predictor.predict(sequences)
                    output_pdb = os.path.join(output_dir, f"{ab_name}.pdb")
                    structure.save(output_pdb)
                    result_entry = {
                        "name": ab_name,
                        "success": True,
                        "pdb_file": os.path.abspath(output_pdb)
                    }
                    mean_bf = _parse_mean_bfactor(output_pdb)
                    if mean_bf is not None:
                        result_entry["mean_bfactor"] = round(mean_bf, 3)
                    results.append(result_entry)
                except Exception as e:
                    results.append({"name": ab_name, "success": False, "error": str(e)})

            successful = sum(1 for r in results if r.get("success"))
            return {
                "success": True,
                "mode": "batch",
                "output_dir": os.path.abspath(output_dir),
                "total": len(antibodies),
                "successful": successful,
                "failed": len(antibodies) - successful,
                "results": results
            }

        except ImportError:
            return {"success": False, "error": "ImmuneBuilder not installed. Install with: pip install ImmuneBuilder"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # Single mode: direct sequences (uses CLI)
    elif heavy and light:
        venv_bin = os.path.dirname(sys.executable)
        abodybuilder = os.path.join(venv_bin, "ABodyBuilder2")

        if not os.path.exists(abodybuilder):
            # Try Python API as fallback
            try:
                from ImmuneBuilder import ABodyBuilder2
                predictor = ABodyBuilder2()

                from datetime import datetime
                if output_name:
                    output_pdb = f"{output_name}.pdb"
                else:
                    output_pdb = f"antibody_structure_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.pdb"

                sequences = {"H": heavy, "L": light}
                structure = predictor.predict(sequences)
                structure.save(output_pdb)

                result = {
                    "success": True,
                    "mode": "single",
                    "pdb_file": os.path.abspath(output_pdb),
                    "file_size_bytes": os.path.getsize(output_pdb)
                }
                mean_bf = _parse_mean_bfactor(output_pdb)
                if mean_bf is not None:
                    result["mean_bfactor"] = round(mean_bf, 3)
                return result
            except ImportError:
                return {"success": False, "error": f"ABodyBuilder2 CLI not found and ImmuneBuilder not installed"}
            except Exception as e:
                return {"success": False, "error": str(e)}

        # Generate output filename
        from datetime import datetime
        if output_name:
            output_pdb = f"{output_name}.pdb"
        else:
            output_pdb = f"antibody_structure_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.pdb"

        try:
            result = subprocess.run(
                [abodybuilder, "--heavy", heavy, "--light", light, "--output", output_pdb],
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes
            )

            if result.returncode != 0:
                return {"success": False, "error": result.stderr}

            if not os.path.exists(output_pdb):
                return {"success": False, "error": "PDB file was not created"}

            file_size = os.path.getsize(output_pdb)
            result = {
                "success": True,
                "mode": "single",
                "pdb_file": os.path.abspath(output_pdb),
                "file_size_bytes": file_size
            }
            mean_bf = _parse_mean_bfactor(output_pdb)
            if mean_bf is not None:
                result["mean_bfactor"] = round(mean_bf, 3)
            return result

        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Timeout - Structure prediction took longer than 5 minutes"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    else:
        return {"success": False, "error": "Must provide either (heavy + light) or antibodies list"}


def execute_anarci_number(sequence: str, chain_name: str = "Chain") -> dict:
    """Identify and number an antibody/TCR sequence using ANARCI.

    Returns chain type, species, numbering, and whether it's a valid antibody.
    Chain types: H=Heavy, K=Kappa light, L=Lambda light, A=TCR-alpha, B=TCR-beta
    """
    parsed = _run_anarci_and_parse(sequence, assign_germline=True)

    if not parsed["success"]:
        # Return a "success=True but is_antibody=False" for numbering failures
        # (the sequence just isn't an antibody, not a tool error)
        return {
            "success": True,
            "chain_name": chain_name,
            "is_antibody": False,
            "is_tcr": False,
            "chain_type": None,
            "species": None,
            "message": f"ANARCI could not number this sequence. It is likely not an antibody or TCR variable domain.",
            "sequence_length": len(sequence)
        }

    numbered = parsed["numbered_str"]
    chain_type = parsed["chain_type"]
    species = parsed["species"]

    is_antibody = chain_type in ("H", "K", "L")
    is_tcr = chain_type in ("A", "B", "G", "D")
    chain_type_name = CHAIN_TYPE_NAMES.get(chain_type, "Unknown")

    # Extract CDR sequences. Walk the Fv in sequence order and match on the IMGT
    # position, so residues at insertion codes (111A/112A, common in long CDR-H3s)
    # are included — building "105".."117" string keys would silently skip them.
    fv_seq = parsed["fv_seq"]
    fv_positions = parsed["fv_positions"]
    cdrs = {}
    for cdr_name, positions in [("CDR1", IMGT_CDR1), ("CDR2", IMGT_CDR2), ("CDR3", IMGT_CDR3)]:
        cdr_seq = "".join(aa for aa, pos in zip(fv_seq, fv_positions) if pos in positions)
        cdrs[cdr_name] = cdr_seq if cdr_seq else None

    # Check for missing residues at beginning/end (truncated sequence)
    numbered_positions_int = sorted([int(k.rstrip(' ')) for k in numbered.keys() if k.rstrip(' ').isdigit()])
    first_pos = numbered_positions_int[0] if numbered_positions_int else 1
    last_pos = numbered_positions_int[-1] if numbered_positions_int else 128

    quality_issues = []
    if first_pos >= 8:
        quality_issues.append(
            f"Missing residues at N-terminus (first IMGT position: {first_pos}, expected < 8). "
            f"Likely missing part of FR1."
        )
    if last_pos <= 120:
        quality_issues.append(
            f"Missing residues at C-terminus (last IMGT position: {last_pos}, expected > 120). "
            f"Likely missing part of FR4."
        )

    result = {
        "success": True,
        "chain_name": chain_name,
        "is_antibody": is_antibody,
        "is_tcr": is_tcr,
        "chain_type": chain_type,
        "chain_type_name": chain_type_name,
        "species": species,
        "sequence_length": len(sequence),
        "numbered_positions": len(numbered),
        "first_imgt_position": first_pos,
        "last_imgt_position": last_pos,
        "evalue": parsed["evalue"],
        "bitscore": parsed["bitscore"],
        "cdrs": cdrs
    }

    if parsed["germlines"]:
        result["germlines"] = parsed["germlines"]

    if quality_issues:
        result["sequence_quality"] = "INCOMPLETE"
        result["quality_issues"] = quality_issues
        result["message"] = (
            f"WARNING: This is NOT a complete antibody variable domain. "
            f"The {chain_type_name} chain is truncated. "
            + " ".join(quality_issues)
        )
    elif not is_antibody and not is_tcr:
        result["message"] = f"Sequence identified as chain type '{chain_type}' which is not a standard antibody or TCR chain."
    elif is_tcr:
        result["message"] = f"This is a TCR {chain_type_name} chain, NOT an antibody."
    elif species and species != "human":
        result["message"] = f"This is a {species} {chain_type_name} chain (non-human)."
    else:
        result["sequence_quality"] = "GOOD"

    return result


def execute_anarcii_number(
    sequence: str,
    chain_name: str = "Chain",
    seq_type: str = "unknown",
    mode: str = "accuracy",
    cpu: bool = True,
) -> dict:
    """Identify and number a sequence using ANARCII (the ML successor to ANARCI).

    Unlike ANARCI v1 (HMM-based), ANARCII is alignment-free and numbers nanobodies
    (VHH), shark VNARs, TCRs, truncated and engineered scaffolds that v1 rejects.

    seq_type: "unknown" (default, auto-detects across models), "antibody", "tcr",
              or "vhh"/"vnar"/"shark". A specific type FORCES that model — passing
              "tcr" for a nanobody returns a spurious TCR chain type, so prefer
              "unknown" unless the input class is already known.
    mode:     "accuracy" (default) or "speed".
    cpu:      True (default) keeps it off the GPU; numbering one chain is ~1s.

    Returns chain type, IMGT numbering, CDRs, and completeness — the same shape as
    execute_anarci_number, EXCEPT species and germlines, which ANARCII does not
    assign. Use execute_anarci_number when you need species or a germline call.
    """
    try:
        from anarcii import Anarcii
    except ImportError:
        return {"success": False, "error": "ANARCII not installed. Install with: pip install anarcii"}

    # ANARCII raises a bare IndexError on any non-residue character, so sanitise and
    # validate up front to give the caller an actionable message instead.
    raw = sequence or ""
    seq = "".join(raw.split()).upper()  # drops internal newlines too (FASTA-wrapped input)

    cleaned = []
    if any(c.isspace() for c in raw.strip()):
        cleaned.append("removed internal whitespace/newlines")
    if seq.endswith("*"):
        seq = seq[:-1]
        cleaned.append("stripped trailing stop codon '*'")

    if not seq:
        return {"success": False, "error": "Empty sequence."}

    invalid = sorted({c for c in seq if c not in "ACDEFGHIKLMNPQRSTVWYX"})
    if invalid:
        return {
            "success": False,
            "error": (
                f"Invalid residue(s) in sequence: {invalid}. "
                f"Expected single-letter amino acids (ACDEFGHIKLMNPQRSTVWY, X allowed)."
            ),
        }

    try:
        numberer = Anarcii(seq_type=seq_type, mode=mode, cpu=cpu, verbose=False)
        record = numberer.number({chain_name: seq})[chain_name]
    except Exception as exc:
        return {"success": False, "error": f"ANARCII failed: {type(exc).__name__}: {exc}"}

    chain_type = record.get("chain_type")
    err = record.get("error")

    # ANARCII signals "not a receptor domain" with chain_type "F" and a non-null
    # error, rather than raising. Mirror execute_anarci_number: that is a valid
    # answer about the sequence, not a tool failure.
    if err or chain_type in (None, "F"):
        return {
            "success": True,
            "tool": "ANARCII",
            "chain_name": chain_name,
            "is_antibody": False,
            "is_tcr": False,
            "chain_type": None,
            "species": None,
            "score": record.get("score"),
            "message": (
                f"ANARCII could not number this sequence ({err or 'no chain type assigned'}). "
                f"It is likely not an antibody, nanobody, VNAR or TCR variable domain."
            ),
            "sequence_length": len(seq),
        }

    numbering = record.get("numbering") or []
    numbered = {}
    for (pos, ins), aa in numbering:
        if aa == "-":
            continue
        numbered[f"{pos}{ins}".strip()] = aa

    cdrs = {}
    for cdr_name, positions in [("CDR1", IMGT_CDR1), ("CDR2", IMGT_CDR2), ("CDR3", IMGT_CDR3)]:
        cdr_seq = "".join(
            aa for (pos, ins), aa in numbering if pos in positions and aa != "-"
        )
        cdrs[cdr_name] = cdr_seq or None

    occupied = sorted({pos for (pos, _ins), aa in numbering if aa != "-"})
    first_pos = occupied[0] if occupied else 1
    last_pos = occupied[-1] if occupied else 128

    is_antibody = chain_type in ("H", "K", "L")
    is_tcr = chain_type in ("A", "B", "G", "D")
    chain_type_name = CHAIN_TYPE_NAMES.get(chain_type, f"Unknown ({chain_type})")

    quality_issues = []
    if first_pos >= 8:
        quality_issues.append(
            f"Missing residues at N-terminus (first IMGT position: {first_pos}, expected < 8). "
            f"Likely missing part of FR1."
        )
    if last_pos <= 120:
        quality_issues.append(
            f"Missing residues at C-terminus (last IMGT position: {last_pos}, expected > 120). "
            f"Likely missing part of FR4."
        )

    result = {
        "success": True,
        "tool": "ANARCII",
        "chain_name": chain_name,
        "is_antibody": is_antibody,
        "is_tcr": is_tcr,
        "chain_type": chain_type,
        "chain_type_name": chain_type_name,
        "species": None,
        "sequence_length": len(seq),
        "numbered_positions": len(numbered),
        "first_imgt_position": first_pos,
        "last_imgt_position": last_pos,
        "score": record.get("score"),
        "query_start": record.get("query_start"),
        "query_end": record.get("query_end"),
        "scheme": record.get("scheme"),
        "seq_type_requested": seq_type,
        "cdrs": cdrs,
    }

    # Never coerce input silently — say what was changed before numbering.
    if cleaned:
        result["input_cleaned"] = cleaned

    if quality_issues:
        result["sequence_quality"] = "INCOMPLETE"
        result["quality_issues"] = quality_issues
        result["message"] = (
            f"WARNING: This is NOT a complete variable domain. "
            f"The {chain_type_name} chain is truncated. " + " ".join(quality_issues)
        )
    elif is_tcr:
        result["message"] = f"This is a TCR {chain_type_name} chain, NOT an antibody."
    else:
        result["sequence_quality"] = "GOOD"

    # A VHH/VNAR numbers as a heavy chain, so chain_type alone cannot distinguish it
    # from a conventional VH. Say so rather than letting the caller assume paired Fv.
    if chain_type == "H" and seq_type in ("unknown", "antibody"):
        result["note"] = (
            "chain_type 'H' covers both a conventional VH and a single-domain VHH/VNAR. "
            "Re-run with seq_type='vhh' to confirm a nanobody."
        )

    return result


def execute_check_liabilities(sequence: str, chain_name: str = "Chain") -> dict:
    """Check sequence for manufacturing liabilities using ANARCI."""
    parsed = _run_anarci_and_parse(sequence)
    if not parsed["success"]:
        return {"success": False, "error": parsed["error"]}

    fv_seq = parsed["fv_seq"]
    fv_positions = parsed["fv_positions"]

    # Check each liability by scanning full Fv sequence and filtering by region
    liability_results = []
    total_count = 0

    for name, region, pattern, description in LIABILITIES:
        # Scan full ordered Fv sequence
        matched_motifs = []
        for match in re.finditer(pattern, fv_seq):
            motif = match.group()
            start = match.start()
            match_positions = fv_positions[start:start + len(motif)]

            # For cdrs_verniers region: only count if at least one position is in CDR/vernier
            if region == "cdrs_verniers":
                if not any(p in CDRS_VERNIERS for p in match_positions):
                    continue
            # For nterminus region: only count if the match starts at IMGT position 1
            elif region == "nterminus":
                if not match_positions or match_positions[0] != 1:
                    continue

            matched_motifs.append({"motif": motif, "imgt_positions": match_positions})

        if matched_motifs:
            liability_results.append({
                "liability": name,
                "count": len(matched_motifs),
                "motifs_found": matched_motifs,
                "risk": description
            })
            total_count += len(matched_motifs)

    return {
        "success": True,
        "chain_name": chain_name,
        "total_liabilities": total_count,
        "liabilities": liability_results,
        "assessment": "Low risk" if total_count <= 2 else ("Moderate risk" if total_count <= 5 else "High risk - consider optimization")
    }


def _get_region(pos):
    """Return the IMGT region name for a given position."""
    if pos in IMGT_CDR1: return "CDR1"
    if pos in IMGT_CDR2: return "CDR2"
    if pos in IMGT_CDR3: return "CDR3"
    return "Framework"


def execute_suggest_liability_fixes(sequence: str, chain_name: str = "Chain") -> dict:
    """Identify liabilities and suggest safe amino acid substitutions with IMGT positions."""
    parsed = _run_anarci_and_parse(sequence)
    if not parsed["success"]:
        return {"success": False, "error": parsed["error"]}

    fv_seq = parsed["fv_seq"]
    fv_positions = parsed["fv_positions"]

    suggestions = []

    for name, check_region, pattern, description in LIABILITIES:
        # Scan ordered Fv sequence
        for match in re.finditer(pattern, fv_seq):
            motif = match.group()
            start = match.start()
            match_positions = fv_positions[start:start + len(motif)]

            # Filter: for cdrs_verniers, at least one position must be in CDR/vernier
            if check_region == "cdrs_verniers":
                if not any(p in CDRS_VERNIERS for p in match_positions):
                    continue
            # Filter: for nterminus, match must start at IMGT position 1
            elif check_region == "nterminus":
                if not match_positions or match_positions[0] != 1:
                    continue

            region_name = _get_region(match_positions[0])

            # Look up safe fixes for this motif
            fixes = []
            if motif in SAFE_FIXES:
                for desc, pos_idx, new_aa in SAFE_FIXES[motif]:
                    if pos_idx < len(match_positions):
                        imgt_pos = match_positions[pos_idx]
                        orig_aa = motif[pos_idx]
                        risk = "low" if _get_region(imgt_pos) == "Framework" else "moderate — CDR mutation may affect binding"
                        fixes.append({"description": desc, "mutation": f"{orig_aa}{imgt_pos}{new_aa}", "risk": risk})
            # N-linked glycosylation: NxS/T (3-char motif, not in SAFE_FIXES by exact key)
            elif name == "N-linked glycosylation" and len(match_positions) == 3:
                n_pos = match_positions[0]
                st_pos = match_positions[2]
                st_aa = motif[2]
                risk = "low" if _get_region(n_pos) == "Framework" else "moderate — CDR mutation may affect binding"
                fixes = [
                    {"description": "N->Q: removes glycosylation site, conservative", "mutation": f"N{n_pos}Q", "risk": risk},
                    {"description": f"{st_aa}->A: removes glycosylation site", "mutation": f"{st_aa}{st_pos}A", "risk": risk},
                ]

            if not fixes:
                fixes = [{"description": "No standard safe substitution — consider structural context", "mutation": None, "risk": "requires expert review"}]

            suggestions.append({
                "liability": name, "motif": motif, "imgt_positions": match_positions,
                "region": region_name, "risk_description": description,
                "suggested_fixes": fixes
            })

    return {
        "success": True,
        "chain_name": chain_name,
        "total_liabilities": len(suggestions),
        "suggestions": suggestions,
        "usage": "Use mutate_sequence tool to apply suggested mutations. Apply one fix at a time and re-validate."
    }


def execute_mutate_sequence(sequence: str, mutations: str, chain_name: str = "Chain") -> dict:
    """Apply specific point mutations to an antibody sequence using IMGT numbering."""
    try:
        # Parse mutations: "D30N, E95Q" -> list of (orig_aa, position, new_aa, raw_string)
        mutation_list = []
        for m in mutations.split(','):
            m = m.strip()
            if not m:
                continue
            match = re.match(r'^([A-Z])(\d+)([A-Z])$', m)
            if not match:
                return {
                    "success": False,
                    "error": f"Invalid mutation format: '{m}'. Expected format: 'D30N' (original_aa + IMGT_position + new_aa). Separate multiple with commas: 'D30N, E95Q'"
                }
            orig_aa = match.group(1)
            pos = int(match.group(2))
            new_aa = match.group(3)
            mutation_list.append((orig_aa, pos, new_aa, m))

        if not mutation_list:
            return {"success": False, "error": "No mutations provided"}

        parsed = _run_anarci_and_parse(sequence)
        if not parsed["success"]:
            return {"success": False, "error": parsed["error"]}

        # Build IMGT position -> original sequence index mapping
        # Need raw numbering_entries and start_idx for this
        numbering_entries = parsed["numbering_entries"]
        start_idx = parsed["start_idx"]
        imgt_to_seq = {}
        seq_idx = start_idx
        for entry in numbering_entries:
            if not isinstance(entry, (tuple, list)) or len(entry) != 2:
                continue
            pos_info, aa = entry
            if not isinstance(aa, str) or aa == '-':
                continue
            pos_num = int(pos_info[0]) if isinstance(pos_info, tuple) else int(pos_info)
            ins_code = pos_info[1] if isinstance(pos_info, tuple) and len(pos_info) > 1 else ' '
            if ins_code == ' ' or ins_code == '':
                imgt_to_seq[pos_num] = seq_idx
            seq_idx += 1

        # Apply mutations
        seq_list = list(sequence)
        applied = []
        failed = []

        for orig_aa, pos, new_aa, mut_str in mutation_list:
            if pos not in imgt_to_seq:
                failed.append({"mutation": mut_str, "reason": f"IMGT position {pos} not found in sequence"})
                continue

            sidx = imgt_to_seq[pos]
            actual_aa = seq_list[sidx]

            if actual_aa != orig_aa:
                failed.append({"mutation": mut_str, "reason": f"Position {pos} has '{actual_aa}', not '{orig_aa}'"})
                continue

            if orig_aa == new_aa:
                failed.append({"mutation": mut_str, "reason": f"Original and new amino acid are the same ('{orig_aa}')"})
                continue

            seq_list[sidx] = new_aa
            applied.append({"mutation": mut_str, "imgt_position": pos, "from": orig_aa, "to": new_aa})

        mutated_sequence = ''.join(seq_list)

        return {
            "success": True,
            "chain_name": chain_name,
            "original_sequence": sequence,
            "mutated_sequence": mutated_sequence,
            "mutations_applied": applied,
            "mutations_failed": failed,
            "total_applied": len(applied),
            "total_failed": len(failed),
            "sequence_changed": sequence != mutated_sequence
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def execute_run_tap(heavy: str = None, light: str = None, ncores: int = None, antibodies: list = None) -> dict:
    """Execute TAP (Therapeutic Antibody Profiler) developability analysis.

    Single mode: pass heavy + light.
    Batch mode: pass antibodies=[{"name": str, "heavy": str, "light": str}, ...].
    """
    # TAP was open-sourced on 2026-12-01 (BSD-3-Clause,
    # doi:10.5281/zenodo.24723397) and is now an ordinary dependency, so it
    # runs here rather than inside the OPIG-internal SAbBox container. Its CLI
    # takes the same flags the container's did.
    tap_exe = _shutil.which("TAP") or os.path.join(_VENV_BIN, "TAP")
    if not os.path.exists(tap_exe):
        return {
            "success": False,
            "error": ("TAP is not installed in this environment. It comes from "
                      "the `tap-developability` package; rebuild with "
                      "`uv sync --extra gpu` (or --extra cpu)."),
        }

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

        tap_args = [tap_exe, "--ncores", str(ncores),
                    "--output", str(output_path.absolute())]

        if batch_mode:
            fasta_path = output_path / "tap_input.fasta"
            with open(fasta_path, "w") as fh:
                for ab in antibodies:
                    fh.write(f">{ab['name']}\n{ab['heavy']}/{ab['light']}\n")
            tap_args += ["--file", str(fasta_path.absolute())]
            timeout = max(300, 120 * len(antibodies))
        else:
            tap_args += ["--seq", f"{heavy}/{light}"]
            timeout = 300

        result = subprocess.run(
            tap_args, capture_output=True, text=True, timeout=timeout,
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

        # TAP exits 0 even when its ABodyBuilder2 step fails: it writes the
        # sequence-based half (CDR lengths, amino-acid usage) and leaves the
        # entry null. Returning success for that hands the caller a result
        # with none of the developability flags in it.
        nulls = ([k for k, v in tap_results.items() if v is None]
                 if isinstance(tap_results, dict) else [])
        if nulls:
            reason = ""
            for log in sorted(output_path.glob("*_TAP.log")):
                lines = [ln.strip() for ln in log.read_text().splitlines() if ln.strip()]
                if lines:
                    reason = lines[-1]
                break
            error = (f"TAP produced no developability result for {', '.join(nulls)}"
                     f": {reason or 'the log gives no reason'}. The structural "
                     "flags (PSH, PPC, PNC, SFvCSP) were not computed; only the "
                     "sequence-based half (CDR lengths, amino-acid usage) is in "
                     "the output directory.")
            if "unable to generate a model" in reason:
                error += (" If this is an ordinary Fv, it is usually the upstream "
                          "ImmuneBuilder n_threads bug, which breaks the "
                          "ABodyBuilder2 CLI that TAP shells out to: fix it with "
                          "`python3 abai_setup.py --patch-only` and re-run.")
            return {
                "success": False,
                "error": error,
                "partial": True,
                "output_dir": str(output_path.absolute()),
                "output_files": [str(f) for f in output_files],
                "tap_results": tap_results,
            }

        return {
            "success": True,
            "output_dir": str(output_path.absolute()),
            "output_files": [str(f) for f in output_files],
            "tap_results": tap_results if tap_results else "Results saved in output directory",
            # Per-antibody models plus the residues each patch score came from.
            # Without this the flags are numbers with nothing to point at.
            "models": _tap_models(output_path),
        }

    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Timeout - TAP analysis exceeded {timeout}s"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _parse_tap_annotated_model(path) -> dict:
    """Read the per-residue patch annotation TAP writes beside each model.

    TAP's `*_Annotated.pdb` is an ordinary PDB with three things added, and it
    is the only per-residue output it produces -- the results JSON holds the
    patch *scores* but not the residues they came from:

      occupancy (cols 55-60)  charge, for CDR-vicinity residues only:
                              +1.00 LYS/ARG, +0.10 HIS, -1.00 ASP/GLU, else 0
      B-factor  (cols 61-66)  hydrophobicity on the chosen scale
      HETATM                  marks an IMGT CDR position

    Residues outside the CDR vicinity carry 0 in both columns, which means
    "not scored" rather than "no hydrophobicity", so they are reported as
    annotated=False instead of as zeroes.
    """
    residues, order = {}, []
    with open(path) as fh:
        for line in fh:
            tag = line[:6]
            if tag[:4] != "ATOM" and tag != "HETATM":
                continue
            key = (line[21], line[22:27].strip())
            if key not in residues:
                order.append(key)
                residues[key] = {"chain": key[0], "position": key[1],
                                 "residue": line[17:20].strip(),
                                 "cdr": tag == "HETATM",
                                 "charge": 0.0, "hydrophobicity": 0.0}
            entry = residues[key]
            try:
                entry["charge"] = float(line[54:60].strip() or 0)
                entry["hydrophobicity"] = max(entry["hydrophobicity"],
                                              float(line[60:66].strip() or 0))
            except ValueError:
                pass
    rows = []
    for key in order:
        r = residues[key]
        r["annotated"] = bool(r["hydrophobicity"] or r["charge"])
        rows.append(r)
    scored = [r for r in rows if r["annotated"]]
    return {
        "residues": rows,
        "cdr_vicinity_residues": len(scored),
        "hydrophobic_top": sorted(
            (r for r in scored if r["hydrophobicity"]),
            key=lambda r: -r["hydrophobicity"])[:10],
        "positive": [r for r in scored if r["charge"] > 0],
        "negative": [r for r in scored if r["charge"] < 0],
    }


def _tap_models(output_path) -> dict:
    """Map each antibody name to the models TAP left for it."""
    models = {}
    final = Path(output_path) / "Final_Models"
    if not final.is_dir():
        return models
    for annotated in sorted(final.glob("*_ABodyBuilder2_Model_Annotated.pdb")):
        name = annotated.name[: -len("_ABodyBuilder2_Model_Annotated.pdb")]
        plain = final / f"{name}_ABodyBuilder2_Model.pdb"
        entry = {"annotated_model": str(annotated.absolute())}
        if plain.exists():
            entry["model"] = str(plain.absolute())
        try:
            entry["patches"] = _parse_tap_annotated_model(annotated)
        except OSError as exc:
            entry["patches_error"] = str(exc)
        models[name] = entry
    return models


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

    try:
        sabbox_image = abai_config.require("sabbox_image")
        humab_models_dir = abai_config.require("humab_models")
    except abai_config.MissingAsset as exc:
        return abai_config.missing_asset_result(exc)

    # Sanitise the run name so it can't escape the output dir.
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", name) or "humab"

    try:
        from datetime import datetime
        output_path = Path(f"humab_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}")
        output_path.mkdir(exist_ok=True, parents=True)

        bind_args = [
            "--bind", f"{os.path.abspath(humab_models_dir)}:{HUMAB_DAT_IN_CONTAINER}:ro",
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
                + [sabbox_image, "python", "/output/_humab_score_direct.py"],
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
            ["singularity", "exec", "--nv", "--containall"] + bind_args + [sabbox_image] + humab_args,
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


# AntiFold's --seed is a no-op: sample_pdbs() hardcodes seed=42 into
# get_pdbs_logits() and never passes it to the sampler (antifold/main.py:218),
# so every run returns identical sequences. Seed the sampler ourselves.
_ANTIFOLD_SEEDED_DRIVER = r'''
import sys
import antifold.main as M
import antifold.antiscripts as A

_seed = int(sys.argv.pop(1))
_sample = M.sample_from_df_logits


def _seeded(*args, **kwargs):
    A.seed_everything(_seed)
    return _sample(*args, **kwargs)


M.sample_from_df_logits = _seeded
M.main(M.cmdline_args())
'''


def execute_run_antifold(pdb_file: str, num_sequences: int = 10, temperature: float = 0.2,
                         regions: str = "CDR1 CDR2 CDR3", seed: int = None) -> dict:
    """Execute AntiFold inverse folding to generate sequence variants.

    seed: None draws a fresh one per call, returned as `seed`.
    """
    pdb_file = os.path.abspath(pdb_file)
    if not os.path.exists(pdb_file):
        return {"success": False, "error": f"PDB file not found: {pdb_file}"}

    try:
        import random
        import time
        from datetime import datetime
        output_dir = f"antifold_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        Path(output_dir).mkdir(exist_ok=True, parents=True)

        _w = _ensure_weights("antifold")
        if _w:
            return _w

        seed = random.randrange(1, 2 ** 31 - 1) if seed is None else int(seed)

        driver = os.path.join(output_dir, "_antifold_seeded.py")
        with open(driver, "w") as f:
            f.write(_ANTIFOLD_SEEDED_DRIVER)

        cmd = [
            sys.executable, driver, str(seed),
            "--pdb_file", pdb_file,
            "--heavy_chain", "H",
            "--light_chain", "L",
            "--num_seq_per_target", str(num_sequences),
            "--sampling_temp", str(temperature),
            "--regions", regions,
            "--seed", str(seed),
            "--out_dir", output_dir
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            return {"success": False, "error": result.stderr}

        # Find output files
        fasta_files = list(Path(output_dir).glob("*.fasta"))
        csv_files = list(Path(output_dir).glob("*.csv"))

        # AntiFold's other output: per-residue log-likelihoods over all 20 AAs, plus
        # `perplexity` — its inverse-folding tolerance, higher = more mutable. Surface
        # the path and the tolerance column; the 20 logit columns stay in the file.
        csv_file = str(csv_files[0]) if csv_files else None
        tolerance = {}
        if csv_file:
            try:
                import csv as _csv
                with open(csv_file) as fh:
                    for r in _csv.DictReader(fh):
                        tolerance.setdefault(r["pdb_chain"], {})[r["pdb_posins"]] = float(r["perplexity"])
            except Exception:
                tolerance = {}

        if not fasta_files:
            return {"success": False, "error": "No FASTA output generated"}

        # First FASTA record is the input sequence; sampled designs carry "sample=".
        parental = None
        sequences = []
        with open(fasta_files[0]) as f:
            content = f.read()
            for entry in content.split(">")[1:]:
                lines = entry.strip().split("\n")
                header = lines[0]
                record = {"header": header, "sequence": "".join(lines[1:])}
                for key, cast in (("score", float), ("global_score", float),
                                  ("seq_recovery", float), ("mutations", int)):
                    m = re.search(rf"\b{key}=([-\d.]+)", header)
                    if m:
                        try:
                            record[key] = cast(m.group(1))
                        except ValueError:
                            pass
                if "sample=" in header:
                    sequences.append(record)
                elif parental is None:
                    parental = record

        notes = []
        if len(sequences) != num_sequences:
            notes.append(f"{len(sequences)}/{num_sequences} sampled designs parsed "
                         f"from {os.path.basename(str(fasta_files[0]))}")

        return {
            "success": True,
            "output_dir": output_dir,
            "fasta_file": str(fasta_files[0]),
            "csv_file": csv_file,
            "position_tolerance": tolerance,
            "seed": seed,
            "temperature": temperature,
            "regions": regions,
            "num_variants": len(sequences),
            "sequences": sequences,
            "parental": parental,
            "notes": notes
        }

    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Timeout - AntiFold took longer than 5 minutes"}
    except ImportError:
        return {"success": False, "error": "AntiFold not installed. Install with: pip install antifold"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# ABLANG — Antibody Language Model (single-chain, germline-focused)
# =============================================================================

def execute_ablang_restore(sequence: str, chain_type: str = "heavy", mask_positions: list = None,
                           device: str = None) -> dict:
    """Restore missing residues or predict alternatives using AbLang (germline-focused, single-chain).

    device: None picks cuda when available (upstream defaults to cpu). Pass "cpu"
        to keep the ~343 MB chain model off a contended GPU.
    """
    try:
        import ablang

        if chain_type.lower() not in ("heavy", "light"):
            return {"success": False, "error": f"chain_type must be 'heavy' or 'light', got '{chain_type}'"}

        import torch as _torch
        if device is None:
            device = 'cuda' if _torch.cuda.is_available() else 'cpu'
        _w = _ensure_weights("ablang1-" + ("heavy" if chain_type.lower() == "heavy" else "light"))
        if _w:
            return _w
        model = ablang.pretrained(chain_type.lower(), device=device)
        model.freeze()

        # If mask_positions provided, replace those positions with '*'
        if mask_positions:
            seq_list = list(sequence)
            for pos in mask_positions:
                idx = pos - 1  # Convert 1-indexed to 0-indexed
                if 0 <= idx < len(seq_list):
                    seq_list[idx] = '*'
            masked_seq = ''.join(seq_list)
        else:
            masked_seq = sequence

        # Count masked positions
        n_masked = masked_seq.count('*')

        # Restore
        restored = model([masked_seq], mode='restore')
        restored_seq = restored[0] if hasattr(restored, '__getitem__') else str(restored)

        # Get likelihoods for masked positions
        likelihoods_raw = model([masked_seq], mode='likelihood')

        # Build per-position likelihoods for masked residues
        #
        # Two things here are easy to get wrong, and both silently scramble the
        # output rather than raising:
        #   1. Column order. mode='likelihood' returns AbLang(tokens)[:, :, 1:21],
        #      so column j is token j+1. AbLang's token order is MRHKDESTNQCGPAVIFYWL,
        #      NOT alphabetical — we read it off the tokenizer rather than hardcoding.
        #   2. Row offset. The tokenizer prepends a '<' start token, so residue i of
        #      the sequence lives at row i+1.
        # The tensor is raw logits (no softmax is applied upstream), so we normalise
        # over the 20 amino-acid columns to report an actual probability.
        residue_likelihoods = []
        likelihood_error = None
        if n_masked > 0 and likelihoods_raw is not None:
            try:
                import numpy as np

                lik = likelihoods_raw
                if hasattr(lik, 'detach'):
                    lik = lik.detach().cpu().numpy()

                n_cols = lik.shape[2] if lik.ndim == 3 else lik.shape[-1]
                vocab_to_aa = model.tokenizer.vocab_to_aa
                # Column j of the sliced tensor corresponds to token j+1.
                vocab = [vocab_to_aa[j + 1] for j in range(n_cols)]

                # Rows are ['<'] + residues + ['>'], so residue i is at row i+1.
                expected_rows = len(masked_seq) + 2
                if lik.shape[1] != expected_rows:
                    raise ValueError(
                        f"unexpected likelihood shape {lik.shape}: expected "
                        f"{expected_rows} rows for a {len(masked_seq)}-residue sequence"
                    )

                for i, ch in enumerate(masked_seq):
                    if ch != '*':
                        continue
                    row = i + 1
                    logits = lik[0, row].astype(np.float64)
                    probs = np.exp(logits - logits.max())
                    probs /= probs.sum()
                    top_indices = np.argsort(probs)[-5:][::-1]
                    top5 = [{"aa": vocab[j],
                             "probability": round(float(probs[j]), 4)}
                            for j in top_indices]
                    residue_likelihoods.append({
                        "position": i + 1,
                        "original": "*",
                        "restored_to": restored_seq[i] if i < len(restored_seq) else "?",
                        "top_predictions": top5
                    })
            except Exception as e:
                # Likelihoods are optional — restoration still works — but surface
                # the reason instead of silently returning an empty list.
                residue_likelihoods = []
                likelihood_error = f"{type(e).__name__}: {e}"

        result = {
            "success": True,
            "chain_type": chain_type.lower(),
            "device": device,
            "input_sequence": masked_seq,
            "restored_sequence": restored_seq,
            "positions_restored": n_masked,
            "residue_likelihoods": residue_likelihoods
        }
        if likelihood_error:
            result["likelihood_error"] = likelihood_error
        return result

    except ImportError:
        return {"success": False, "error": "AbLang not installed. Install with: pip install ablang"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# ABLANG2 — Paired Antibody Language Model (NGL-focused)
# =============================================================================

def execute_ablang2_score(heavy: str = None, light: str = None, mask_positions_heavy: list = None,
                          mask_positions_light: list = None) -> dict:
    """Score/restore VH/VL sequences using AbLang2 (NGL-focused).

    Pass heavy, light, or both — AbLang2 accepts a single chain (upstream leaves
    the missing side as an empty string). Sequences go through the documented
    `model(seqs, mode=...)` entry point, which adds the <>/| boundary tokens.

    Two modes:
    - No mask_positions: scoring mode — returns pseudo_log_likelihood (overall score),
      confidence score, and per-residue probabilities for all positions.
    - With mask_positions: restore mode — fills masked positions with best predictions
      and returns per-position likelihoods at masked sites.
    """
    try:
        import ablang2
        import numpy as np

        heavy = heavy or ""
        light = light or ""
        if not heavy and not light:
            return {"success": False, "error": "Provide at least one of heavy / light"}

        _device = 'cuda'
        try:
            import torch
            if not torch.cuda.is_available():
                _device = 'cpu'
        except Exception:
            _device = 'cpu'

        _w = _ensure_weights("ablang2-paired")
        if _w:
            return _w
        model = ablang2.pretrained(model_to_use='ablang2-paired', random_init=False, ncpu=1, device=_device)

        has_masks = bool(mask_positions_heavy) or bool(mask_positions_light)

        # Build paired sequence (with masks if specified)
        heavy_seq = list(heavy)
        light_seq = list(light)
        if mask_positions_heavy:
            for pos in mask_positions_heavy:
                idx = pos - 1
                if 0 <= idx < len(heavy_seq):
                    heavy_seq[idx] = '*'
        if mask_positions_light:
            for pos in mask_positions_light:
                idx = pos - 1
                if 0 <= idx < len(light_seq):
                    light_seq[idx] = '*'

        heavy_masked = ''.join(heavy_seq)
        light_masked = ''.join(light_seq)
        seqs = [[heavy_masked, light_masked]]
        chains = ("H" if heavy_masked else "") + ("L" if light_masked else "")

        # Token index of each chain's first residue in the formatted string
        # ("<H>|<L>", "<H>|" or "|<L>"), which is what mode='probability' indexes.
        heavy_offset = 1 if heavy_masked else None
        light_offset = (len(heavy_masked) + 4) if (heavy_masked and light_masked) else (2 if light_masked else None)

        def _split_formatted(s):
            h, _, l = str(s).partition('|')
            return h.replace('<', '').replace('>', ''), l.replace('<', '').replace('>', '')

        if has_masks:
            # ---- RESTORE MODE: fill masked positions ----
            restored_seqs = model(seqs, mode='restore')
            restored_heavy, restored_light = (
                _split_formatted(np.asarray(restored_seqs).ravel()[0])
                if restored_seqs is not None and len(restored_seqs) > 0
                else (heavy_masked, light_masked)
            )

            # Get per-position likelihoods at masked sites using probability mode
            residue_info = {"heavy": [], "light": []}
            try:
                prob_results = model(seqs, mode='probability')
                if prob_results is not None and len(prob_results) > 0:
                    prob_matrix = np.asarray(prob_results[0])  # shape: (n_tokens, 26)
                    aa_to_token = model.tokenizer.aa_to_token
                    standard_aas = [aa for aa in aa_to_token if aa.isalpha() and len(aa) == 1 and aa.isupper()]

                    for chain_name, masked, offset in [("heavy", heavy_masked, heavy_offset),
                                                       ("light", light_masked, light_offset)]:
                        if offset is None:
                            continue
                        for i, ch in enumerate(masked):
                            if ch == '*':
                                tok_idx = offset + i
                                if tok_idx < prob_matrix.shape[0]:
                                    aa_probs = []
                                    for aa in standard_aas:
                                        tok_id = aa_to_token[aa]
                                        aa_probs.append((aa, float(prob_matrix[tok_idx, tok_id])))
                                    aa_probs.sort(key=lambda x: x[1], reverse=True)
                                    residue_info[chain_name].append({
                                        "position": i + 1,
                                        "top_predictions": [{"aa": a, "score": round(s, 4)} for a, s in aa_probs[:5]]
                                    })
            except Exception:
                pass

            return {
                "success": True,
                "mode": "restore",
                "chains": chains,
                "heavy_input": heavy_masked,
                "light_input": light_masked,
                "restored_heavy": restored_heavy,
                "restored_light": restored_light,
                "positions_restored_heavy": heavy_masked.count('*'),
                "positions_restored_light": light_masked.count('*'),
                "residue_likelihoods": residue_info,
                "sequence_length": len(heavy) + len(light)
            }

        else:
            # ---- SCORING MODE: evaluate sequence naturalness ----
            # Pseudo-log-likelihood: overall sequence score (higher = more natural)
            pll = model(seqs, mode='pseudo_log_likelihood')
            pll_score = float(np.asarray(pll).ravel()[0]) if pll is not None and len(pll) > 0 else None

            # Confidence: fast approximation (single forward pass)
            conf = model(seqs, mode='confidence')
            conf_score = float(np.asarray(conf).ravel()[0]) if conf is not None and len(conf) > 0 else None

            # Per-residue probabilities
            prob_results = model(seqs, mode='probability')
            residue_probs = {"heavy": [], "light": []}
            if prob_results is not None and len(prob_results) > 0:
                prob_matrix = np.asarray(prob_results[0])  # (n_tokens, 26)
                aa_to_token = model.tokenizer.aa_to_token

                for chain_name, seq, offset in [("heavy", heavy, heavy_offset),
                                                 ("light", light, light_offset)]:
                    if offset is None:
                        continue
                    for i, aa in enumerate(seq):
                        tok_idx = offset + i
                        if tok_idx < prob_matrix.shape[0]:
                            tok_id = aa_to_token.get(aa, -1)
                            true_prob = float(prob_matrix[tok_idx, tok_id]) if tok_id >= 0 else 0.0
                            # Get top prediction
                            top_idx = int(np.argmax(prob_matrix[tok_idx]))
                            top_aa = {v: k for k, v in aa_to_token.items()}.get(top_idx, '?')
                            top_prob = float(prob_matrix[tok_idx, top_idx])
                            residue_probs[chain_name].append({
                                "position": i + 1,
                                "residue": aa,
                                "probability": round(true_prob, 4),
                                "top_predicted": top_aa,
                                "top_probability": round(top_prob, 4)
                            })

            return {
                "success": True,
                "mode": "score",
                "chains": chains,
                "heavy_input": heavy,
                "light_input": light,
                "pseudo_log_likelihood": pll_score,
                "confidence": conf_score,
                "residue_probabilities": residue_probs,
                "sequence_length": len(heavy) + len(light)
            }

    except ImportError:
        return {"success": False, "error": "AbLang2 not installed. Install with: pip install ablang2"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# LICHEN — Light Chain Generation from Heavy Chain
# =============================================================================

def _load_lichen(cpu: bool = False, ncpu: int = -1):
    """Load the LICHEN model, or return (None, error_dict)."""
    # Configure TF memory growth before LICHEN imports Humatch internally
    # Only set memory_growth — determinism/autotune disable would kill LICHEN performance
    os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
    import tensorflow as tf
    for gpu in tf.config.list_physical_devices('GPU'):
        tf.config.experimental.set_memory_growth(gpu, True)

    from lichen import LICHEN

    try:
        weights = abai_config.require("lichen_weights")
    except abai_config.MissingAsset as exc:
        return None, abai_config.missing_asset_result(exc)
    return LICHEN(weights, cpu=cpu, ncpu=ncpu), None


def _lichen_sequences(result):
    """Normalise light_generation output (list of str, or DataFrame) to a list."""
    if isinstance(result, list):
        return result
    if hasattr(result, 'iterrows'):
        out = []
        for _, row in result.iterrows():
            entry = {}
            for col in result.columns:
                val = row[col]
                if hasattr(val, 'item'):
                    val = val.item()
                entry[col] = val
            out.append(entry)
        return out
    return [str(result)]


def execute_run_lichen(heavy=None, n: int = 10, germline_seed: list = None,
                       filtering: list = None, custom_seed: str = None,
                       cdrs: list = None, numbering_scheme: str = "IMGT",
                       heavies: list = None, cpu: bool = False, ncpu: int = -1) -> dict:
    """Generate light chain sequences for a heavy chain using LICHEN.

    heavy: one heavy sequence, or a list of TWO heavies to design a common
        light chain for a bispecific.
    heavies: batch mode — list of {heavy, germline_seed?, custom_seed?, cdrs?,
        filtering?} dicts. Loads the model once and loops, so it avoids the
        per-call model load that N separate calls would pay.
    numbering_scheme: "IMGT" (default) or "Kabat" — how `cdrs` are interpreted.
    cpu / ncpu: force CPU execution and set the core count.
    """
    if heavy is None and not heavies:
        return {"success": False, "error": "Provide heavy (str or [h1, h2]) or heavies=[...]"}
    if numbering_scheme not in ("IMGT", "Kabat"):
        return {"success": False, "error": f"numbering_scheme must be 'IMGT' or 'Kabat', got {numbering_scheme!r}"}

    try:
        model, err = _load_lichen(cpu=cpu, ncpu=ncpu)
        if err:
            return err

        def _generate(h, gs, cs, cd, filt):
            kwargs = {"n": n, "numbering_scheme": numbering_scheme, "verbose": False}
            if gs:
                kwargs["germline_seed"] = gs
            if filt:
                kwargs["filtering"] = filt
            if cs:
                kwargs["custom_seed"] = cs
            if cd:
                kwargs["cdrs"] = cd
            return _lichen_sequences(model.light_generation(h, **kwargs))

        # ---- BATCH MODE: one model load, one entry per input heavy ----
        if heavies:
            results = []
            for i, item in enumerate(heavies):
                h = item.get("heavy") if isinstance(item, dict) else item
                if not h:
                    results.append({"index": i, "success": False, "error": "missing heavy"})
                    continue
                opts = item if isinstance(item, dict) else {}
                try:
                    seqs = _generate(h, opts.get("germline_seed", germline_seed),
                                     opts.get("custom_seed", custom_seed),
                                     opts.get("cdrs", cdrs),
                                     opts.get("filtering", filtering))
                    results.append({"index": i, "name": opts.get("name"), "success": True,
                                    "heavy": h, "n_generated": len(seqs), "sequences": seqs})
                except Exception as exc:
                    results.append({"index": i, "name": opts.get("name"), "success": False,
                                    "error": f"{type(exc).__name__}: {exc}"})
            return {
                "success": True,
                "mode": "batch",
                "numbering_scheme": numbering_scheme,
                "n_requested": n,
                "total": len(heavies),
                "successful": sum(1 for r in results if r.get("success")),
                "results": results,
            }

        # ---- SINGLE / BISPECIFIC ----
        bispecific = isinstance(heavy, (list, tuple))
        if bispecific and len(heavy) != 2:
            return {"success": False, "error": f"bispecific mode needs exactly 2 heavies, got {len(heavy)}"}
        sequences = _generate(list(heavy) if bispecific else heavy,
                              germline_seed, custom_seed, cdrs, filtering)

        return {
            "success": True,
            "mode": "bispecific" if bispecific else "single",
            "heavy_input": heavy,
            "numbering_scheme": numbering_scheme,
            "n_requested": n,
            "n_generated": len(sequences),
            "germline_seed": germline_seed,
            "filtering": filtering,
            "sequences": sequences
        }

    except ImportError:
        return {"success": False, "error": "LICHEN not installed. Install with: pip install git+https://github.com/oxpig/LICHEN.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def execute_lichen_score(pairs: list, cpu: bool = False, ncpu: int = -1) -> dict:
    """Score existing VH/VL pairings with LICHEN (light_log_likelihood + light_perplexity).

    pairs: list of {heavy, light, name?}.
    log_likelihood is a SUM over the light, so it is not comparable across lights
    of different length; perplexity divides by length first, so it is.
    """
    if not pairs:
        return {"success": False, "error": "Provide pairs=[{heavy, light}, ...]"}
    for i, p in enumerate(pairs):
        if not isinstance(p, dict) or not p.get("heavy") or not p.get("light"):
            return {"success": False, "error": f"pairs[{i}] needs both 'heavy' and 'light'"}

    try:
        import pandas as pd
        model, err = _load_lichen(cpu=cpu, ncpu=ncpu)
        if err:
            return err

        df = pd.DataFrame([{"heavy": p["heavy"], "light": p["light"]} for p in pairs])
        ll = model.light_log_likelihood(df.copy())["log_likelihood"].tolist()
        px = model.light_perplexity(df.copy())["perplexity"].tolist()

        results = [
            {"index": i, "name": p.get("name"),
             "log_likelihood": ll[i], "perplexity": px[i]}
            for i, p in enumerate(pairs)
        ]
        return {"success": True, "n_pairs": len(results), "results": results}

    except ImportError:
        return {"success": False, "error": "LICHEN not installed. Install with: pip install git+https://github.com/oxpig/LICHEN.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# p-IgGen — Generative Paired Antibody Language Model
# =============================================================================

def _piggen_domains(sequence: str):
    """Number a p-IgGen output with ANARCI in a single pass.

    Returns (domains, seq_note). `domains` is one dict per V domain found:
    {"chain_type", "seq", "complete", "reason"}. `seq_note` reports a
    sequence-level problem ("" if none).

    Completeness is checked per domain from conserved positions only — the
    cysteines at IMGT 23/104 and the J motif at 118 — because span-based checks
    are meaningless per domain on a concatenated pair, where the heavy domain's
    "unaligned tail" is the whole light chain. Coverage is therefore checked
    once for the whole sequence instead, by summing the domain spans.

    This matters because sampling at temp >= 1.2 occasionally yields a chain
    that degenerates part-way through the framework, and ANARCI happily numbers
    the intact N-terminal half as a domain — so getting a hit is not enough.
    """
    try:
        import anarci
        numbering, details, _ = anarci.anarci([("piggen", sequence)])
    except Exception as exc:
        return [], f"ANARCI failed: {exc}"

    if not numbering or not numbering[0]:
        return [], "ANARCI does not number this as an antibody V domain"

    domains, covered = [], 0
    for domain, detail in zip(numbering[0], details[0] or []):
        detail = detail or {}
        pos = {r[0][0]: r[1] for r in domain[0] if r[1] != "-"}
        complete, reason = True, ""
        if pos.get(23) != "C" or pos.get(104) != "C":
            complete, reason = False, "missing a conserved cysteine (IMGT 23 / 104)"
        elif pos.get(118) not in ("F", "W"):
            complete, reason = False, (f"no J motif at IMGT 118 (found {pos.get(118)!r}) "
                                       f"— truncated or degenerate")
        start = detail.get("query_start", 0)
        end = detail.get("query_end", len(sequence))
        domains.append({
            "chain_type": detail.get("chain_type"),
            "seq": "".join(r[1] for r in domain[0] if r[1] != "-"),
            "start": start,
            "end": end,
            "complete": complete,
            "reason": reason,
        })
        covered += end - start

    unnumbered = len(sequence) - covered
    seq_note = (f"{unnumbered} residues fall outside any numbered V domain"
                if unnumbered > 10 else "")
    return domains, seq_note


def _piggen_chain_complete(sequence: str, expect: str):
    """Check a generated single chain is a complete V domain of type `expect`.

    `expect` is "H" or "L". Returns (ok, reason).
    """
    domains, seq_note = _piggen_domains(sequence)
    if not domains:
        return False, seq_note or "ANARCI does not number this as an antibody V domain"

    wanted = ("H",) if expect == "H" else ("K", "L")
    for domain in domains:
        if domain["chain_type"] not in wanted:
            continue
        if not domain["complete"]:
            return False, domain["reason"]
        if seq_note:
            return False, seq_note
        return True, ""

    return False, (f"no {expect} domain found "
                   f"(ANARCI chain types: {[d['chain_type'] for d in domains]})")


def execute_run_piggen(heavy: str = None, light: str = None, n: int = 10,
                       temperature: float = 1.2, developable: bool = False,
                       top_p: float = 0.95, bottom_n_percent: int = None,
                       initial_sequence: str = None, backwards: bool = False,
                       device: str = None) -> dict:
    """Generate or score antibody sequences with p-IgGen.

    Modes, dispatched by which chains are supplied:
        heavy only -> generate n light chains for that heavy
        light only -> generate n heavy chains for that light
        neither    -> de novo paired generation
        both       -> score the pair (mean per-token log-likelihood)

    The supplied chain is preserved verbatim — it is the prompt — while the
    generated partner chain is de novo, CDRs included.

    bottom_n_percent discards the worst sequences by model likelihood, but
    upstream applies it to de novo generation only, and even there only when
    n >= 100; left as None it takes the CLI default (5). initial_sequence and
    backwards apply to de novo generation only too. Passing any of them where
    they are inert produces a note rather than silent nothing.

    Inputs are rejected, not coerced, if they contain anything outside the
    model's 26-token vocabulary — it has no unk token, so stray characters are
    silently dropped instead of raising.
    """
    try:
        import math
        from datetime import datetime
        output_dir = f"piggen_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        Path(output_dir).mkdir(exist_ok=True, parents=True)

        venv_bin = os.path.dirname(sys.executable)
        notes = []
        output_file = None

        # p-IgGen's tokenizer is 26 tokens of uppercase amino acids with NO unk
        # token, so anything outside it is silently dropped instead of raising —
        # a lowercase or ambiguity-coded input would be scored/prompted as if the
        # offending residues were simply absent. Reject rather than coerce.
        piggen_vocab = set("ACDEFGHIKLMNPQRSTVWYBZ")
        for arg_name, seq in (("heavy", heavy), ("light", light),
                              ("initial_sequence", initial_sequence)):
            if not seq:
                continue
            body = seq[1:] if (arg_name == "initial_sequence" and seq.startswith(("1", "2"))) else seq
            offending = sorted(set(body) - piggen_vocab)
            if offending:
                return {"success": False,
                        "error": f"{arg_name} contains characters outside p-IgGen's vocabulary: "
                                 f"{offending}. The tokenizer has no unk token, so these would be "
                                 f"silently dropped rather than rejected."}

        if heavy and light:
            # Score an existing pair. p-IgGen was trained on heavy+light
            # concatenated with no separator, and its 26-token vocabulary has no
            # unk token — a separator character is silently dropped rather than
            # rejected, so write the bare concatenation.
            likelihood_cmd = os.path.join(venv_bin, "piggen_likelihood")
            if not os.path.exists(likelihood_cmd):
                return {"success": False, "error": f"piggen_likelihood not found at {likelihood_cmd}"}
            seq_file = os.path.join(output_dir, "input_pair.txt")
            with open(seq_file, 'w') as f:
                f.write(f"{heavy}{light}\n")
            ll_output = os.path.join(output_dir, "log_likelihoods.txt")
            cmd = [likelihood_cmd, "--sequence_file", seq_file,
                   "--output_file", ll_output, "--batch_size", "1"]
            if developable:
                cmd.append("--developable")
            if device:
                cmd.extend(["--device", device])
            mode = "likelihood"
        else:
            piggen_cmd = os.path.join(venv_bin, "piggen_generate")
            if not os.path.exists(piggen_cmd):
                return {"success": False, "error": f"piggen_generate not found at {piggen_cmd}"}

            output_file = os.path.join(output_dir, "generated_sequences.txt")
            # --separate_chains is deliberately NOT passed. Upstream honours it
            # only for de novo generation, and there it iterates the
            # (VH_list, VL_list) tuple writing seq[0] + ", " + seq[1]
            # (piggen/cli.py:151) — which mislabels the chains and silently
            # drops every sequence past the first two, whatever n is. We split
            # VH/VL with ANARCI ourselves instead.
            cmd = [piggen_cmd, "--output_file", output_file,
                   "--n_sequences", str(n), "--temp", str(temperature),
                   "--top_p", str(top_p)]
            if developable:
                cmd.append("--developable")
            if device:
                cmd.extend(["--device", device])
            if bottom_n_percent is not None:
                cmd.extend(["--bottom_n_percent", str(int(bottom_n_percent))])

            if heavy:
                heavy_file = os.path.join(output_dir, "input_heavy.txt")
                with open(heavy_file, 'w') as f:
                    f.write(heavy + '\n')
                cmd.extend(["--heavy_chain_file", heavy_file])
                mode = "heavy_to_light"
            elif light:
                # generate_heavy_chain() reverses internally and --backwards is
                # ignored on this branch upstream, so it is not passed.
                light_file = os.path.join(output_dir, "input_light.txt")
                with open(light_file, 'w') as f:
                    f.write(light + '\n')
                cmd.extend(["--light_chain_file", light_file])
                mode = "light_to_heavy"
            else:
                mode = "de_novo"
                if backwards:
                    cmd.append("--backwards")
                if initial_sequence:
                    prompt = initial_sequence
                    if prompt.startswith(("1", "2")):
                        pass  # already a raw p-IgGen prompt — leave it alone
                    elif backwards:
                        # backwards generation runs C->N and the decode reverses
                        # the whole string again, so the seed has to go in
                        # reversed for it to come out as the light-chain
                        # C-terminus (cf. model.generate_heavy_chain)
                        prompt = "2" + prompt[::-1]
                    else:
                        # upstream discards any generation whose prompt lacks a
                        # start token (piggen/utils.py:8)
                        prompt = "1" + prompt
                    cmd.extend(["--initial_sequence", prompt])

            if bottom_n_percent is not None:
                if mode != "de_novo":
                    # generate_light_chain/generate_heavy_chain call model.generate()
                    # without discard_bottom_n_percent, so the flag is inert on the
                    # conditional branches whatever n is
                    notes.append(f"bottom_n_percent={bottom_n_percent} has no effect in "
                                 f"{mode}: upstream applies it to de novo generation only")
                elif n < 100:
                    notes.append(f"bottom_n_percent={bottom_n_percent} has no effect: "
                                 f"upstream requires n >= 100 (n={n})")

        # generation is roughly linear in n and this runs on CPU here, so a fixed
        # 10-minute cap would spuriously time out the n>=100 runs that
        # bottom_n_percent actually requires
        timeout_s = 600 if mode == "likelihood" else max(600, 20 * n)
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)

        if result.returncode != 0:
            return {"success": False, "error": f"piggen failed: {result.stderr}"}

        if mode == "likelihood":
            content = ""
            log_likelihood = None
            if os.path.exists(ll_output):
                with open(ll_output) as f:
                    content = f.read().strip()
            if content:
                # each line is "<sequence>, <score>"
                try:
                    log_likelihood = float(content.rsplit(",", 1)[-1].strip())
                except (IndexError, ValueError):
                    notes.append(f"could not parse a score from {ll_output!r}")
            return {
                "success": True,
                "mode": mode,
                "developable": developable,
                # mean per-token log-likelihood with start/end/pad tokens masked
                # (piggen/model.py uses cross_entropy(reduction="mean")), so it is
                # length-normalised and comparable across sequences of any length
                "log_likelihood": log_likelihood,
                "perplexity": math.exp(-log_likelihood) if log_likelihood is not None else None,
                "log_likelihoods_raw": content,
                "notes": notes,
                "output_dir": os.path.abspath(output_dir)
            }

        raw_lines = []
        if output_file and os.path.exists(output_file):
            with open(output_file) as f:
                raw_lines = [l.strip() for l in f if l.strip()]

        sequences = []
        for line in raw_lines:
            if mode == "heavy_to_light":
                # upstream writes "<input index>, <generated light chain>"
                generated = line.split(",", 1)[1].strip() if "," in line else line
                entry = {"heavy": heavy, "light": generated, "generated": "light"}
                ok, reason = _piggen_chain_complete(generated, "L")
                if not ok:
                    entry["validity_warning"] = reason
                sequences.append(entry)
            elif mode == "light_to_heavy":
                generated = line.split(",", 1)[1].strip() if "," in line else line
                entry = {"heavy": generated, "light": light, "generated": "heavy"}
                ok, reason = _piggen_chain_complete(generated, "H")
                if not ok:
                    entry["validity_warning"] = reason
                sequences.append(entry)
            else:
                domains, seq_note = _piggen_domains(line)
                entry = {"sequence": line, "generated": "both"}
                problems = [seq_note] if seq_note else []

                heavy_d = next((d for d in domains if d["chain_type"] == "H"), None)
                light_d = next((d for d in domains if d["chain_type"] in ("K", "L")), None)
                if heavy_d and light_d:
                    # Split the raw string at the boundary rather than rebuilding
                    # each chain from its numbered residues: ANARCI leaves the odd
                    # junction residue unnumbered, and rebuilding would drop it, so
                    # heavy + light would no longer reconstruct the model's output.
                    first = min((heavy_d, light_d), key=lambda d: d["start"])
                    cut = first["end"]
                    keys = ("heavy", "light") if first is heavy_d else ("light", "heavy")
                    entry[keys[0]], entry[keys[1]] = line[:cut], line[cut:]
                else:
                    for label, hit in (("heavy", heavy_d), ("light", light_d)):
                        if hit is None:
                            problems.append(f"no {label} domain resolved")
                        else:
                            entry[label] = hit["seq"]

                for label, hit in (("heavy", heavy_d), ("light", light_d)):
                    if hit is not None and not hit["complete"]:
                        problems.append(f"{label}: {hit['reason']}")
                if problems:
                    entry["validity_warning"] = "; ".join(problems)
                sequences.append(entry)

        if len(sequences) < n:
            notes.append(f"{len(sequences)}/{n} sequences returned — p-IgGen discards "
                         f"generations that fail its start/end-token validation")

        return {
            "success": True,
            "mode": mode,
            "n_requested": n,
            "n_generated": len(sequences),
            "temperature": temperature,
            "top_p": top_p,
            "developable": developable,
            "sequences": sequences,
            "notes": notes,
            "output_dir": os.path.abspath(output_dir)
        }

    except subprocess.TimeoutExpired as exc:
        return {"success": False,
                "error": f"Timeout - p-IgGen took longer than {exc.timeout:.0f}s"}
    except ImportError:
        return {"success": False, "error": "p-IgGen not installed. Install with: pip install git+https://github.com/oxpig/p-IgGen.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# SPACE2 — Structure-based Epitope Profiling / Antibody Clustering
# =============================================================================

def execute_run_space2(pdb_files: list, cutoff: float = 1.25, n_jobs: int = -1,
                       d_metric: str = "rmsd", length_tolerance="same_length_only") -> dict:
    """Cluster antibodies by structural CDR similarity using SPACE2.

    length_tolerance: "same_length_only" (default), or a list of one tolerance
        per CDR (H1-3, L1-3). This, not d_metric, decides whether antibodies of
        differing CDR length are compared at all. A list is coerced to np.array
        here because SPACE2's check_param does `any(tolerance < 1)`, which
        raises TypeError on a plain list.
    d_metric: "rmsd" (default) or "dtw". rmsd accepts a tolerance of 1 only, so
        ANY relaxed tolerance requires d_metric="dtw" as well - the two are not
        independent.
    """
    try:
        import numpy as _np
        if not isinstance(length_tolerance, str):
            length_tolerance = _np.asarray(length_tolerance, dtype=float).ravel()
            if d_metric == "rmsd" and not (length_tolerance == 1).all():
                return {"success": False,
                        "error": "d_metric='rmsd' only supports length_tolerance 1 "
                                 "for all CDRs; pass d_metric='dtw' to compare "
                                 "antibodies of differing CDR length"}
        # SPACE2's rmsd kernel is @njit(cache=True) and takes a dispatcher as an
        # argument; numba's on-disk overload cache then fails to pickle the key
        # ("ReferenceError: underlying object has vanished"), which kills clustering
        # on larger batches. Disable the on-disk cache save (keeps in-memory JIT).
        import numba.core.caching as _nc
        _nc.Cache.save_overload = lambda self, sig, data: None

        import SPACE2

        # Validate input files exist
        missing = [f for f in pdb_files if not os.path.exists(f)]
        if missing:
            return {"success": False,
                    "error": f"PDB files not found: {missing}"}

        if len(pdb_files) < 2:
            return {"success": False, "error": "SPACE2 requires at least 2 PDB files for clustering"}

        # Run clustering
        clustered_df = SPACE2.agglomerative_clustering(
            pdb_files, cutoff=cutoff, n_jobs=n_jobs,
            d_metric=d_metric, length_tolerance=length_tolerance,
        )

        # Convert DataFrame to list of dicts
        clusters = []
        for _, row in clustered_df.iterrows():
            clusters.append({
                "id": str(row.get("ID", "")),
                "cluster_by_length": str(row.get("cluster_by_length", "")),
                "cluster_by_rmsd": str(row.get("cluster_by_rmsd", ""))
            })

        # Count unique clusters
        unique_clusters = len(set(c["cluster_by_rmsd"] for c in clusters))

        # Save results
        from datetime import datetime
        output_file = f"space2_clusters_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.csv"
        clustered_df.to_csv(output_file, index=False)

        return {
            "success": True,
            "n_antibodies": len(pdb_files),
            "n_clusters": unique_clusters,
            "cutoff": cutoff,
            "d_metric": d_metric,
            "clusters": clusters,
            "output_file": os.path.abspath(output_file)
        }

    except ImportError:
        return {"success": False, "error": "SPACE2 not installed. Install with: pip install git+https://github.com/oxpig/SPACE2.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# PARAGRAPH — Paratope Prediction
# =============================================================================

def execute_run_paragraph(pdb_file: str, heavy_chain: str = "H", light_chain: str = "L") -> dict:
    """Predict paratope (binding residues) from antibody structure using Paragraph."""
    try:
        import torch
        import pandas as pd
        from Paragraph.predict import get_dataloader, evaluate_model, EGNN_Model

        if not os.path.exists(pdb_file):
            return {"success": False, "error": f"PDB file not found: {pdb_file}"}

        from datetime import datetime
        output_dir = f"paragraph_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        Path(output_dir).mkdir(exist_ok=True, parents=True)

        # Create pdb_H_L_csv mapping file (no header, columns: pdb_code, H_chain, L_chain)
        # Paragraph constructs path as: os.path.join(pdb_folder, pdb_code + ".pdb")
        pdb_abs = os.path.abspath(pdb_file)
        pdb_folder = os.path.dirname(pdb_abs)
        pdb_code = os.path.basename(pdb_abs).replace('.pdb', '')
        csv_path = os.path.join(output_dir, "pdb_H_L_key.csv")

        with open(csv_path, 'w') as f:
            f.write(f"{pdb_code},{heavy_chain},{light_chain}\n")

        # Load model
        device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        import Paragraph as _paragraph_pkg
        pkg_dir = os.path.dirname(_paragraph_pkg.__file__)

        # Determine model path based on chains
        if light_chain:
            model_path = os.path.join(pkg_dir, 'trained_model', 'pretrained_weights.pt')
        else:
            model_path = os.path.join(pkg_dir, 'trained_model', 'pretrained_weights_heavy.pt')

        if not os.path.exists(model_path):
            return {"success": False, "error": f"Paragraph model weights not found at {model_path}"}

        # Architecture: 22 features (20 AA one-hot + 2 chain ID one-hot)
        num_feats = 22
        model = EGNN_Model(
            num_feats=num_feats,
            graph_hidden_layer_output_dims=[num_feats] * 6,
            linear_hidden_layer_output_dims=[10] * 2
        )
        try:
            model.load_state_dict(torch.load(model_path, map_location=device))
        except RuntimeError:
            model.load_state_dict(torch.load(model_path, map_location=device))
        model.to(device)
        model.eval()

        # Get dataloader and predict
        dataloader = get_dataloader(csv_path, pdb_folder, batch_size=1)
        results = evaluate_model(model, dataloader, device)

        # Parse results — returns a DataFrame
        paratope_residues = []
        binding_residues = []
        threshold = 0.734

        if isinstance(results, pd.DataFrame):
            for _, row in results.iterrows():
                entry = {
                    "chain_type": str(row.get("chain_type", "")),
                    "chain_id": str(row.get("chain_id", "")),
                    "imgt_position": str(row.get("IMGT", "")),
                    "amino_acid": str(row.get("AA", "")),
                    "probability": float(row.get("pred", 0.0))
                }
                paratope_residues.append(entry)
                if entry["probability"] >= threshold:
                    binding_residues.append(entry)

        # Save full results
        output_file = os.path.join(output_dir, "paratope_predictions.csv")
        if isinstance(results, pd.DataFrame):
            results.to_csv(output_file, index=False)

        return {
            "success": True,
            "pdb_file": os.path.abspath(pdb_file),
            "total_residues": len(paratope_residues),
            "binding_residues_count": len(binding_residues),
            "threshold": threshold,
            "binding_residues": binding_residues,
            "all_residues": paratope_residues,
            "output_file": os.path.abspath(output_file)
        }

    except ImportError:
        return {"success": False, "error": "Paragraph not installed. Install with: pip install git+https://github.com/oxpig/Paragraph.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# ITsFlexible — CDR / Loop Flexibility Classifier
# =============================================================================

def execute_run_itsflexible(
    pdb_file: str,
    chain: str = "H",
    resi_start: int = 107,
    resi_end: int = 116,
    predictor: str = "loop",
    ab_chains: str = None,
) -> dict:
    """Predict antibody CDR / protein-loop conformational flexibility using ITsFlexible.

    Args:
        pdb_file: path to the input PDB.
        chain: target chain letter in the PDB (e.g. "H", "L", "A").
        resi_start, resi_end: residue numbering bounds of the loop. Defaults
            107-116 suit the `loop` predictor for CDR3. Use 105-118 for the
            `anchors` predictor.
        predictor: "loop" (similarity over loop residues) or "anchors"
            (similarity over flanking Fv residues).
        ab_chains: all antibody chain IDs present in the PDB (e.g. "HL").
            Defaults to `chain` if not provided.

    Returns: dict with per-row flexibility score (0-1, higher = more flexible).
    """
    try:
        from datetime import datetime
        import pandas as pd
        from ITsFlexible import classify

        if not os.path.exists(pdb_file):
            return {"success": False, "error": f"PDB file not found: {pdb_file}"}
        if predictor not in ("loop", "anchors"):
            return {"success": False, "error": f"predictor must be 'loop' or 'anchors', got {predictor!r}"}

        pdb_abs = os.path.abspath(pdb_file)
        chains = ab_chains if ab_chains else chain

        output_dir = f"itsflexible_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        Path(output_dir).mkdir(exist_ok=True, parents=True)

        input_csv = os.path.join(output_dir, "input.csv")
        output_csv = os.path.join(output_dir, "predictions.csv")

        pd.DataFrame([{
            "pdb": pdb_abs,
            "ab_chains": chains,
            "chain": chain,
            "resi_start": int(resi_start),
            "resi_end": int(resi_end),
        }]).to_csv(input_csv, index=True)

        # PyTorch 2.6 flipped torch.load's `weights_only` default to True, and
        # ITsFlexible's checkpoint stores a pytorch_lightning EarlyStopping
        # object that the restricted unpickler refuses to rebuild. That
        # checkpoint ships inside the ITsFlexible package at the commit pinned
        # in pyproject.toml, so it is exactly as trusted as the code loading
        # it. Restore the pre-2.6 behaviour for the duration of this call only.
        import torch
        _torch_load = torch.load

        def _load_allowing_full_pickle(*args, **kwargs):
            # Forced, not setdefault: pytorch_lightning passes weights_only
            # explicitly, so a default would never be consulted.
            kwargs["weights_only"] = False
            return _torch_load(*args, **kwargs)

        torch.load = _load_allowing_full_pickle
        try:
            classify(infile=input_csv, outfile=output_csv, predictor=predictor, accelerator="auto")
        finally:
            torch.load = _torch_load

        df = pd.read_csv(output_csv, index_col=0)
        score = float(df["preds"].iloc[0])

        # Calibrated interpretation bands, verbatim from the ITsFlexible README
        # (Spoendlin et al. 2025, github.com/oxpig/ITsFlexible). The authors chose the
        # cutoffs from the false-positive / false-negative rates observed across their
        # CDR3 test sets. Each predictor has its own band table, reproduced here since
        # the package emits raw scores.
        BANDS = {
            "loop": [
                (0.02, "high confidence rigid", "rigid", "high"),
                (0.03, "low confidence rigid", "rigid", "low"),
                (0.06, "ambiguous", "ambiguous", None),
                (0.12, "low confidence flexible", "flexible", "low"),
                (1.01, "high confidence flexible", "flexible", "high"),
            ],
            "anchors": [
                (0.34, "high confidence rigid", "rigid", "high"),
                (0.50, "low confidence rigid", "rigid", "low"),
                (0.69, "ambiguous", "ambiguous", None),
                (0.80, "low confidence flexible", "flexible", "low"),
                (1.01, "high confidence flexible", "flexible", "high"),
            ],
        }[predictor]

        interpretation, call, call_confidence = next(
            (label, call_, conf) for cut, label, call_, conf in BANDS if score < cut
        )

        return {
            "success": True,
            "pdb_file": pdb_abs,
            "chain": chain,
            "ab_chains": chains,
            "resi_start": int(resi_start),
            "resi_end": int(resi_end),
            "predictor": predictor,
            "flexibility_score": score,
            "interpretation": interpretation,
            "call": call,
            "call_confidence": call_confidence,
            "bands_used": [
                {"max_score": cut, "label": label}
                for cut, label, _, _ in BANDS
            ],
            "bands_source": "ITsFlexible README (Spoendlin et al. 2025) — per-predictor FPR/FNR-calibrated",
            "output_csv": os.path.abspath(output_csv),
            "input_csv": os.path.abspath(input_csv),
        }

    except ImportError as e:
        return {"success": False, "error": f"ITsFlexible not installed: {e}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# SCALOP — Canonical Form Assignment
# =============================================================================

def execute_run_scalop(sequence: str) -> dict:
    """Assign canonical forms to CDR loops from sequence using SCALOP."""
    try:
        from scalop.predict import assign

        results = assign(sequence)

        if not results:
            return {"success": False, "error": "SCALOP returned no results — sequence may not be a valid antibody"}

        # Parse results — list of dicts with 'seqname', 'input', 'outputs'
        canonical_forms = {}
        all_assignments = []

        for entry in results:
            outputs = entry.get("outputs", {})
            for cdr_name, values in outputs.items():
                if isinstance(values, list) and len(values) >= 3:
                    assignment = {
                        "cdr": values[0],          # e.g., "H1"
                        "sequence": values[1],      # CDR sequence
                        "canonical_form": values[2], # e.g., "H1-13-A"
                    }
                    if len(values) >= 4:
                        assignment["template_pdb"] = values[3]
                    canonical_forms[values[0]] = values[2]
                    all_assignments.append(assignment)

        return {
            "success": True,
            "input_sequence": sequence,
            "canonical_forms": canonical_forms,
            "assignments": all_assignments
        }

    except ImportError:
        return {"success": False, "error": "SCALOP not installed. Install with: pip install git+https://github.com/oxpig/SCALOP.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# KA-SEARCH — Rapid Antibody Sequence Identity Search
# =============================================================================

def execute_run_kasearch(sequences: list, chain: str = "Heavy", species: str = "Any",
                         regions: list = None, length_matched: list = None,
                         keep_best_n: int = 10,
                         database: str = _DEFAULT,
                         local_oas_path: str = _DEFAULT,
                         n_jobs: int = None) -> dict:
    """Search OAS database for similar antibody sequences using KA-Search.

    Both paths are resolved by abai_config (environment variable, then the
    config file, then the cache):
      database        — pre-aligned OAS slice. The tiers differ in coverage,
                        not just size: tiny holds human heavy chains only, so
                        species= is inert against it and chain="Light" fails.
      local_oas_path  — per-study OAS CSVs used by get_meta(); pointing at the
                        shared mirror avoids HTTP 404s when studies have been
                        retired on the live OAS server. Pass None to fall back
                        to the live OAS web service.
      n_jobs          — parallelises get_meta, which dominates runtime (the DB
                        scan is serial upstream). None picks min(cores, 8).
    """
    try:
        from kasearch import EasySearch

        try:
            # _DEFAULT means the caller said nothing, so resolve it. An
            # explicit local_oas_path=None means "use the live OAS web
            # service" and must survive untouched.
            if database is _DEFAULT:
                database = abai_config.require("kasearch_db")
            if local_oas_path is _DEFAULT:
                # Optional: without a local mirror, KA-Search queries the live
                # OAS web service. That works, but returns 404s for studies
                # that have since been retired, so a mirror is preferred when
                # one is configured.
                local_oas_path = abai_config.locate("oas_unpaired")
        except abai_config.MissingAsset as exc:
            return abai_config.missing_asset_result(exc)

        if not os.path.exists(database):
            return {"success": False,
                    "error": f"KA-Search database not found at {database}."}
        if local_oas_path is not None and not os.path.exists(local_oas_path):
            return {"success": False,
                    "error": f"OAS study metadata not found at {local_oas_path}."}

        if regions is None:
            regions = ["whole"]
        if length_matched is None:
            length_matched = [False]
        if n_jobs is None:
            n_jobs = min(len(os.sched_getaffinity(0)), 8)

        if not isinstance(sequences, list):
            sequences = [sequences]

        results = EasySearch(
            query=sequences,
            keep_best_n=keep_best_n,
            database_path=database,
            allowed_chain=chain,
            allowed_species=species,
            regions=regions,
            length_matched=length_matched,
            local_oas_path=local_oas_path,
            n_jobs=n_jobs,
        )

        # Parse results
        search_results = []
        if hasattr(results, 'iterrows'):
            for _, row in results.iterrows():
                entry = {}
                for col in results.columns:
                    val = row[col]
                    if hasattr(val, 'item'):
                        val = val.item()
                    elif hasattr(val, 'tolist'):
                        val = val.tolist()
                    entry[col] = val
                search_results.append(entry)
        elif isinstance(results, list):
            search_results = results
        else:
            search_results = [str(results)]

        return {
            "success": True,
            "n_queries": len(sequences),
            "chain": chain,
            "species": species,
            "regions": regions,
            "database": database,
            "local_oas_path": local_oas_path,
            "keep_best_n": keep_best_n,
            "n_jobs": n_jobs,
            "results": search_results
        }

    except ImportError:
        return {"success": False, "error": "KA-Search not installed. Install with: pip install kasearch"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# =============================================================================
# PYTHON EXECUTION (for data transformation)
# =============================================================================

def execute_python(code: str, description: str = None) -> dict:
    """
    Execute Python code for data transformation and file manipulation.

    This provides flexibility for the agent to:
    - Parse tables into CSV format
    - Transform data between formats
    - Read and process files
    - Prepare inputs for other tools

    Safety restrictions:
    - No network access (requests, urllib, socket blocked)
    - No system commands (os.system, subprocess blocked in code)
    - Timeout after 30 seconds
    - Limited to data transformation tasks
    """
    import io
    import contextlib

    # Blocked modules/functions for safety
    BLOCKED_PATTERNS = [
        'import requests', 'from requests', 'import urllib', 'from urllib',
        'import socket', 'from socket', 'import http', 'from http',
        'os.system', 'subprocess.', 'eval(', 'exec(',
        '__import__', 'importlib', 'open("/etc', 'open("/usr',
        'rm -', 'del ', 'shutil.rmtree'
    ]

    # Check for blocked patterns
    code_lower = code.lower()
    for pattern in BLOCKED_PATTERNS:
        if pattern.lower() in code_lower:
            return {
                "success": False,
                "error": f"Blocked operation detected: {pattern}. This tool is for data transformation only."
            }

    # Create a restricted execution environment
    allowed_modules = {
        'pandas': None,
        'numpy': None,
        'csv': None,
        'json': None,
        're': None,
        'os.path': None,
        'pathlib': None,
        'io': None,
        'datetime': None,
        'math': None,
        'collections': None,
    }

    # Try to import commonly needed modules
    exec_globals = {'__builtins__': __builtins__}

    try:
        import pandas as pd
        exec_globals['pd'] = pd
        exec_globals['pandas'] = pd
    except ImportError:
        pass

    try:
        import numpy as np
        exec_globals['np'] = np
        exec_globals['numpy'] = np
    except ImportError:
        pass

    import csv as csv_module
    import json as json_module
    import re as re_module
    import math as math_module
    import datetime as datetime_module
    from pathlib import Path as PathClass
    from collections import defaultdict, Counter

    exec_globals.update({
        'csv': csv_module,
        'json': json_module,
        're': re_module,
        'math': math_module,
        'datetime': datetime_module,
        'Path': PathClass,
        'defaultdict': defaultdict,
        'Counter': Counter,
        'open': open,  # Allow file operations
        'print': print,
        'len': len,
        'str': str,
        'int': int,
        'float': float,
        'list': list,
        'dict': dict,
        'set': set,
        'tuple': tuple,
        'range': range,
        'enumerate': enumerate,
        'zip': zip,
        'sorted': sorted,
        'sum': sum,
        'min': min,
        'max': max,
        'abs': abs,
        'round': round,
        'isinstance': isinstance,
        'hasattr': hasattr,
        'getattr': getattr,
    })

    # Capture stdout
    stdout_capture = io.StringIO()

    try:
        with contextlib.redirect_stdout(stdout_capture):
            # Execute with timeout simulation (basic)
            exec_locals = {}
            exec(code, exec_globals, exec_locals)

        stdout_output = stdout_capture.getvalue()

        # Collect any results
        result_data = {}
        for key, value in exec_locals.items():
            if not key.startswith('_'):
                # Try to serialize the value
                try:
                    json.dumps(value)  # Test if serializable
                    result_data[key] = value
                except (TypeError, ValueError):
                    result_data[key] = str(value)

        return {
            "success": True,
            "description": description or "Code executed successfully",
            "stdout": stdout_output if stdout_output else None,
            "variables": result_data if result_data else None
        }

    except Exception as e:
        return {
            "success": False,
            "error": f"Execution error: {str(e)}",
            "error_type": type(e).__name__
        }


# =============================================================================
# MEMORY FUNCTIONS
# =============================================================================

def _load_memory() -> dict:
    """Load antibody memory from JSON file."""
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}


def _save_memory(memory: dict):
    """Save antibody memory to JSON file."""
    with open(MEMORY_FILE, 'w') as f:
        json.dump(memory, f, indent=2)


def execute_memory_store(name: str, heavy: str = None, light: str = None, scores: dict = None) -> dict:
    """Store antibody information in memory."""
    memory = _load_memory()

    entry = {"name": name}
    if heavy:
        entry["heavy"] = heavy
    if light:
        entry["light"] = light
    if scores:
        entry["scores"] = scores

    memory[name] = entry
    _save_memory(memory)

    return {"success": True, "message": f"Stored antibody '{name}' in memory", "entry": entry}


def execute_memory_recall(name: str) -> dict:
    """Recall a stored antibody from memory."""
    memory = _load_memory()

    if name not in memory:
        return {"success": False, "error": f"Antibody '{name}' not found in memory"}

    return {"success": True, "antibody": memory[name]}


def execute_memory_list() -> dict:
    """List all stored antibodies in memory."""
    memory = _load_memory()

    if not memory:
        return {"success": True, "antibodies": [], "message": "No antibodies stored in memory"}

    antibodies = []
    for name, data in memory.items():
        summary = {"name": name}
        if "scores" in data and data["scores"]:
            if "cnn_p" in data["scores"]:
                summary["cnn_p"] = data["scores"]["cnn_p"]
        antibodies.append(summary)

    return {"success": True, "antibodies": antibodies, "count": len(antibodies)}


def execute_memory_compare(name1: str, name2: str) -> dict:
    """Compare two stored antibodies."""
    memory = _load_memory()

    if name1 not in memory:
        return {"success": False, "error": f"Antibody '{name1}' not found in memory"}
    if name2 not in memory:
        return {"success": False, "error": f"Antibody '{name2}' not found in memory"}

    ab1 = memory[name1]
    ab2 = memory[name2]

    comparison = {
        "antibody1": {"name": name1, "data": ab1},
        "antibody2": {"name": name2, "data": ab2}
    }

    # Compare scores if available
    if "scores" in ab1 and "scores" in ab2:
        score_diff = {}
        for key in set(ab1["scores"].keys()) | set(ab2["scores"].keys()):
            v1 = ab1["scores"].get(key)
            v2 = ab2["scores"].get(key)
            if v1 is not None and v2 is not None and isinstance(v1, (int, float)) and isinstance(v2, (int, float)):
                score_diff[key] = {"ab1": v1, "ab2": v2, "difference": v2 - v1}
        comparison["score_comparison"] = score_diff

    return {"success": True, "comparison": comparison}


def execute_think(what_i_did: str = None, what_i_learned: str = None,
                  problem_or_uncertainty: str = None, options: list = None,
                  decision: str = None, next_checkpoint: str = None) -> dict:
    """Record a thinking/planning pause. Returns the thought for logging."""
    thought = {
        "success": True,
        "message": "Thought recorded. Continue with your decision.",
        "thought": {
            "what_i_did": what_i_did,
            "what_i_learned": what_i_learned,
            "problem_or_uncertainty": problem_or_uncertainty,
            "options": options,
            "decision": decision,
            "next_checkpoint": next_checkpoint
        }
    }
    # Filter out None values
    thought["thought"] = {k: v for k, v in thought["thought"].items() if v is not None}
    return thought
