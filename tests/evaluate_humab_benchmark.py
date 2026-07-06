"""
Evaluate agent output against experimental ground truth for the HumAb benchmark.

Usage:
    python tests/evaluate_humab_benchmark.py <agent_results_dir>

Ground truth is extracted on-the-fly from the Excel file (supp/Hu-mAb_Results.xlsx).
Precursor sequences come from data/benchmark_input.csv.

agent_results_dir should contain CSVs named results_case_<N>.csv with columns:
    case_id, name, VH, VL
"""

import argparse
import json
import os
import sys
from pathlib import Path

import pandas as pd

# Add project root for tool imports
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, PROJECT_ROOT)

EXCEL_PATH = os.path.join(PROJECT_ROOT, "supp", "Hu-mAb_Results.xlsx")
BENCHMARK_INPUT = os.path.join(PROJECT_ROOT, "data", "benchmark_input.csv")


def extract_ground_truth_from_excel(excel_path, benchmark_csv):
    """Extract experimental sequences from Excel, match to case_ids via precursor sequences."""
    # Load precursor sequences (case_id -> heavy, light)
    bench = pd.read_csv(benchmark_csv)
    precursors = {row["case_id"]: (row["heavy"], row["light"]) for _, row in bench.iterrows()}

    # Read Excel
    df = pd.read_excel(excel_path, sheet_name="All Results", header=None)

    # Find antibody blocks: look for rows where first column has antibody names
    # and subsequent rows have "Precursor"/"Experimental" labels
    gt_rows = []
    current_name = None
    precursor_h, precursor_l = None, None
    experimental_h, experimental_l = None, None

    # Strategy: find columns with sequence data (single amino acid letters)
    # The Excel has per-residue columns. We need to concatenate them into full sequences.
    # First, identify the structure by scanning for "Precursor" and "Experimental" labels.

    for idx, row in df.iterrows():
        vals = [str(v).strip() for v in row.values if pd.notna(v) and str(v).strip()]
        if not vals:
            continue

        # Check if this row has "Precursor" or "Experimental" label
        row_str = " ".join(vals[:5]).lower()

        if "precursor" in row_str and "heavy" in row_str:
            # Extract amino acids from remaining columns
            precursor_h = _extract_sequence_from_row(row)
        elif "precursor" in row_str and "light" in row_str:
            precursor_l = _extract_sequence_from_row(row)
        elif "experimental" in row_str and "heavy" in row_str:
            experimental_h = _extract_sequence_from_row(row)
        elif "experimental" in row_str and "light" in row_str:
            experimental_l = _extract_sequence_from_row(row)

            # After getting experimental light, we have a complete block
            if precursor_h and experimental_h:
                # Match to case_id by precursor sequence
                case_id = _match_precursor(precursor_h, precursor_l, precursors)
                if case_id:
                    gt_rows.append({
                        "case_id": case_id,
                        "precursor_heavy": precursor_h,
                        "precursor_light": precursor_l,
                        "experimental_heavy": experimental_h,
                        "experimental_light": experimental_l,
                    })
                precursor_h = precursor_l = experimental_h = experimental_l = None

    if not gt_rows:
        print("ERROR: Could not extract ground truth from Excel.")
        print("Provide a pre-extracted CSV with: case_id, precursor_heavy, precursor_light, experimental_heavy, experimental_light")
        sys.exit(1)

    return {r["case_id"]: r for r in gt_rows}


def _extract_sequence_from_row(row):
    """Extract amino acid sequence from a row with per-residue columns."""
    aa_set = set("ACDEFGHIKLMNPQRSTVWY")
    residues = []
    for v in row.values:
        s = str(v).strip() if pd.notna(v) else ""
        if len(s) == 1 and s.upper() in aa_set:
            residues.append(s.upper())
    return "".join(residues) if residues else None


def _match_precursor(prec_h, prec_l, precursors):
    """Match precursor sequences to a case_id from benchmark_input.csv."""
    best_id, best_score = None, 0
    for cid, (bh, bl) in precursors.items():
        # Use simple overlap score
        score = 0
        if prec_h and bh:
            min_len = min(len(prec_h), len(bh))
            score += sum(a == b for a, b in zip(prec_h[:min_len], bh[:min_len]))
        if prec_l and bl:
            min_len = min(len(prec_l), len(bl))
            score += sum(a == b for a, b in zip(prec_l[:min_len], bl[:min_len]))
        if score > best_score:
            best_score = score
            best_id = cid
    # Require at least 80% match
    threshold = 0.8 * (len(prec_h or "") + len(prec_l or ""))
    return best_id if best_score >= threshold else None


def load_ground_truth(gt_path, benchmark_csv):
    """Load ground truth from CSV or Excel."""
    if gt_path.endswith(".xlsx") or gt_path.endswith(".xls"):
        return extract_ground_truth_from_excel(gt_path, benchmark_csv)
    else:
        gt = pd.read_csv(gt_path)
        return {row["case_id"]: row for _, row in gt.iterrows()}


def human_germline_distance(sequence):
    """Compute distance to closest human V-gene germline.

    Returns dict with:
        gene: closest human V-gene name
        imgt_identity: % identity at aligned IMGT positions (V-gene region, skips gaps)
        levenshtein: edit distance on V-gene region only (IMGT 1-104, FW1-FW3, no CDR3)
        n_mutations: number of IMGT-aligned positions where query differs from germline
    """
    try:
        import Levenshtein as lev
        from anarci import anarci, all_germlines, get_identity
        results = anarci([('seq', sequence)], scheme='imgt', output=False,
                         allow=set(['H', 'K', 'L', 'A', 'B', 'G', 'D']),
                         assign_germline=True)
        if not results[0][0]:
            return {"gene": None, "imgt_identity": None, "levenshtein": None, "n_mutations": None}
        numbering_list, start, end = results[0][0][0]
        chain_type = results[1][0][0]['chain_type']
        # Build 128-char IMGT state sequence
        pos_to_aa = {}
        for (pos_num, ins_code), aa in numbering_list:
            if ins_code == ' ' and 1 <= pos_num <= 128:
                pos_to_aa[pos_num] = aa
        state_seq = ''.join(pos_to_aa.get(i, '-') for i in range(1, 129))
        # Find closest human V-gene
        vgenes = all_germlines['V'].get(chain_type, {}).get('human', {})
        best_gene, best_id, best_germ = None, 0, None
        for gene, germ_seq in vgenes.items():
            identity = get_identity(state_seq, germ_seq)
            if identity > best_id:
                best_id = identity
                best_gene = gene
                best_germ = germ_seq
        if not best_germ:
            return {"gene": None, "imgt_identity": None, "levenshtein": None, "n_mutations": None}
        # Count IMGT-aligned mutations (positions where both have residues but differ)
        n_mutations = 0
        for i in range(128):
            s, g = state_seq[i], best_germ[i]
            if s != '-' and g != '-' and s.upper() != g.upper():
                n_mutations += 1
        # Levenshtein on V-gene region only (IMGT positions 1-104 = FW1-CDR1-FW2-CDR2-FW3)
        # This avoids CDR3/J-gene confusion since V-gene germline has gaps at 105-128
        query_vgene = ''.join(state_seq[i] for i in range(104) if state_seq[i] != '-')
        germ_vgene = ''.join(best_germ[i] for i in range(104) if best_germ[i] != '-')
        lev_dist = lev.distance(query_vgene, germ_vgene)
        return {
            "gene": best_gene,
            "imgt_identity": round(best_id * 100, 1),
            "levenshtein": lev_dist,
            "n_mutations": n_mutations,
        }
    except Exception:
        return {"gene": None, "imgt_identity": None, "levenshtein": None, "n_mutations": None}


def sequence_identity(seq1, seq2):
    """Compute % sequence identity between two sequences."""
    if not seq1 or not seq2:
        return 0.0, len(seq1 or seq2)
    min_len = min(len(seq1), len(seq2))
    max_len = max(len(seq1), len(seq2))
    matches = sum(a == b for a, b in zip(seq1[:min_len], seq2[:min_len]))
    n_diff = max_len - matches
    identity = matches / max_len * 100 if max_len > 0 else 0
    return identity, n_diff


def extract_cdrs(sequence, chain_type):
    """Extract CDR sequences using ANARCI numbering."""
    try:
        from claude_agent import _run_anarci_and_parse
        parsed = _run_anarci_and_parse(sequence)
        if not parsed["success"]:
            return {}
        numbered = parsed["numbered_int"]
        cdrs = {}
        for name, start, end in [("CDR1", 27, 38), ("CDR2", 56, 65), ("CDR3", 105, 117)]:
            cdr_seq = "".join(numbered.get(i, "") for i in range(start, end + 1))
            prefix = "H" if chain_type.upper() in ("H", "HEAVY") else "L"
            cdrs[f"{prefix}-{name}"] = cdr_seq
        return cdrs
    except Exception:
        return {}


def score_humanness(heavy, light):
    """Score humanness using Humatch."""
    try:
        from claude_agent import execute_humatch_classify
        r = execute_humatch_classify(heavy=heavy, light=light)
        if r["success"]:
            return {"CNN_H": r["cnn_h"], "CNN_L": r["cnn_l"], "CNN_P": r["cnn_p"]}
    except Exception:
        pass
    return {"CNN_H": None, "CNN_L": None, "CNN_P": None}


def score_tap(heavy, light):
    """Score TAP flags."""
    try:
        from claude_agent import execute_run_tap
        r = execute_run_tap(heavy, light)
        if r["success"]:
            tap = r.get("tap_results", {})
            if "Fv1" in tap:
                tap = tap["Fv1"]
            flags = tap.get("Flags", {})
            return flags
    except Exception:
        pass
    return {}


def count_liabilities(heavy, light):
    """Count liabilities for both chains."""
    try:
        from claude_agent import execute_check_liabilities
        rh = execute_check_liabilities(heavy, "Heavy")
        rl = execute_check_liabilities(light, "Light")
        h_count = rh["total_liabilities"] if rh["success"] else None
        l_count = rl["total_liabilities"] if rl["success"] else None
        return h_count, l_count
    except Exception:
        return None, None


def check_canonical_forms(sequence):
    """Get SCALOP canonical forms."""
    try:
        from claude_agent import execute_run_scalop
        r = execute_run_scalop(sequence)
        if r["success"]:
            return r["canonical_forms"]
    except Exception:
        pass
    return {}


def evaluate_case(case_id, agent_candidates, experimental_heavy, experimental_light,
                  precursor_heavy, precursor_light, run_tools=True, gt_row_extra=None):
    """Evaluate agent candidates against experimental ground truth for one case.

    gt_row_extra: dict with pre-computed experimental scores (CNN_P, TAP_flags, etc.)
                  from a previous run saved to the GT CSV.
    """
    result = {"case_id": case_id, "n_candidates": len(agent_candidates)}
    gt_row_extra = gt_row_extra or {}

    # CDRs of precursor (for preservation check)
    precursor_cdrs_h = extract_cdrs(precursor_heavy, "H")
    precursor_cdrs_l = extract_cdrs(precursor_light, "L")
    precursor_scalop_h = check_canonical_forms(precursor_heavy) if run_tools else {}
    precursor_scalop_l = check_canonical_forms(precursor_light) if run_tools else {}

    # Germline distance of precursor (baseline)
    prec_gl_h = human_germline_distance(precursor_heavy)
    prec_gl_l = human_germline_distance(precursor_light)
    result["precursor_germline"] = {"heavy": prec_gl_h, "light": prec_gl_l}

    # Germline distance of experimental
    exp_gl_h = human_germline_distance(experimental_heavy)
    exp_gl_l = human_germline_distance(experimental_light)

    # Score experimental sequence (same metrics as agent candidates)
    exp_cdrs_h = extract_cdrs(experimental_heavy, "H")
    exp_cdrs_l = extract_cdrs(experimental_light, "L")
    exp_cdrs_preserved_h = all(
        exp_cdrs_h.get(k) == v for k, v in precursor_cdrs_h.items()
    ) if precursor_cdrs_h else None
    exp_cdrs_preserved_l = all(
        exp_cdrs_l.get(k) == v for k, v in precursor_cdrs_l.items()
    ) if precursor_cdrs_l else None

    result["experimental"] = {
        "germline_heavy": exp_gl_h,
        "germline_light": exp_gl_l,
        "cdrs_preserved_heavy": exp_cdrs_preserved_h,
        "cdrs_preserved_light": exp_cdrs_preserved_l,
    }

    # Check for pre-computed experimental scores in GT CSV
    has_exp_precomputed = gt_row_extra.get("exp_CNN_P") is not None
    if has_exp_precomputed:
        cnn_p = float(gt_row_extra["exp_CNN_P"]) if gt_row_extra.get("exp_CNN_P") is not None else None
        cnn_h = float(gt_row_extra["exp_CNN_H"]) if gt_row_extra.get("exp_CNN_H") is not None else None
        cnn_l = float(gt_row_extra["exp_CNN_L"]) if gt_row_extra.get("exp_CNN_L") is not None else None
        result["experimental"]["humanness"] = {"CNN_H": cnn_h, "CNN_L": cnn_l, "CNN_P": cnn_p}

        tap_str = str(gt_row_extra.get("exp_TAP_flags", ""))
        if tap_str and tap_str != "nan":
            tap_flags = {}
            if "all_green" in tap_str.lower():
                for flag_name in ["L", "PSH", "PPC", "PNC", "SFvCSP"]:
                    tap_flags[flag_name] = "green"
            else:
                for flag_name in ["L", "PSH", "PPC", "PNC", "SFvCSP"]:
                    tap_flags[flag_name] = "green"
                for part in tap_str.split(","):
                    if ":" in part:
                        k, v = part.strip().split(":", 1)
                        tap_flags[k.strip()] = v.strip()
            result["experimental"]["tap_flags"] = tap_flags
        else:
            result["experimental"]["tap_flags"] = {}

        liab_h = int(gt_row_extra["exp_liabilities_H"]) if gt_row_extra.get("exp_liabilities_H") is not None else None
        liab_l = int(gt_row_extra["exp_liabilities_L"]) if gt_row_extra.get("exp_liabilities_L") is not None else None
        result["experimental"]["liabilities_H"] = liab_h
        result["experimental"]["liabilities_L"] = liab_l
    elif run_tools:
        exp_humanness = score_humanness(experimental_heavy, experimental_light)
        exp_tap = score_tap(experimental_heavy, experimental_light)
        exp_liab_h, exp_liab_l = count_liabilities(experimental_heavy, experimental_light)
        exp_scalop_h = check_canonical_forms(experimental_heavy)
        exp_scalop_l = check_canonical_forms(experimental_light)
        result["experimental"].update({
            "humanness": exp_humanness,
            "tap_flags": exp_tap,
            "liabilities_H": exp_liab_h,
            "liabilities_L": exp_liab_l,
            "canonical_forms_match_heavy": exp_scalop_h == precursor_scalop_h if exp_scalop_h and precursor_scalop_h else None,
            "canonical_forms_match_light": exp_scalop_l == precursor_scalop_l if exp_scalop_l and precursor_scalop_l else None,
        })

    # Evaluate each candidate
    best_identity = 0
    best_candidate = None
    candidates_eval = []

    for cand in agent_candidates:
        vh = cand.get("VH", "")
        vl = cand.get("VL", "")
        name = cand.get("name", "unknown")

        # Sequence identity to experimental
        id_h, diff_h = sequence_identity(vh, experimental_heavy)
        id_l, diff_l = sequence_identity(vl, experimental_light)
        avg_identity = (id_h + id_l) / 2

        # CDR preservation vs precursor
        cand_cdrs_h = extract_cdrs(vh, "H")
        cand_cdrs_l = extract_cdrs(vl, "L")
        cdrs_preserved_h = all(
            cand_cdrs_h.get(k) == v for k, v in precursor_cdrs_h.items()
        ) if precursor_cdrs_h else None
        cdrs_preserved_l = all(
            cand_cdrs_l.get(k) == v for k, v in precursor_cdrs_l.items()
        ) if precursor_cdrs_l else None

        # Germline distance of candidate
        gl_h = human_germline_distance(vh)
        gl_l = human_germline_distance(vl)

        cand_eval = {
            "name": name,
            "identity_heavy": round(id_h, 1),
            "identity_light": round(id_l, 1),
            "identity_avg": round(avg_identity, 1),
            "mutations_diff_heavy": diff_h,
            "mutations_diff_light": diff_l,
            "cdrs_preserved_heavy": cdrs_preserved_h,
            "cdrs_preserved_light": cdrs_preserved_l,
            "germline_heavy": gl_h,
            "germline_light": gl_l,
        }

        # Use pre-computed scores from agent CSV if available, otherwise run tools
        has_precomputed = cand.get("CNN_P") is not None
        if has_precomputed:
            cnn_p = float(cand["CNN_P"]) if cand.get("CNN_P") is not None else None
            cnn_h = float(cand["CNN_H"]) if cand.get("CNN_H") is not None else None
            cnn_l = float(cand["CNN_L"]) if cand.get("CNN_L") is not None else None
            cand_eval["humanness"] = {"CNN_H": cnn_h, "CNN_L": cnn_l, "CNN_P": cnn_p}

            # Parse TAP flags from CSV string (e.g. "all_green" or "L:amber,SFvCSP:amber")
            tap_str = str(cand.get("TAP_flags", ""))
            if tap_str and tap_str != "nan" and tap_str != "not_assessed":
                tap_flags = {}
                if "all_green" in tap_str.lower():
                    for flag_name in ["L", "PSH", "PPC", "PNC", "SFvCSP"]:
                        tap_flags[flag_name] = "green"
                else:
                    for flag_name in ["L", "PSH", "PPC", "PNC", "SFvCSP"]:
                        tap_flags[flag_name] = "green"  # default
                    for part in tap_str.split(","):
                        if ":" in part:
                            k, v = part.strip().split(":", 1)
                            tap_flags[k.strip()] = v.strip()
                cand_eval["tap_flags"] = tap_flags
            else:
                cand_eval["tap_flags"] = {}

            liab_h = int(cand["liabilities_H"]) if cand.get("liabilities_H") is not None else None
            liab_l = int(cand["liabilities_L"]) if cand.get("liabilities_L") is not None else None
            cand_eval["liabilities_H"] = liab_h
            cand_eval["liabilities_L"] = liab_l
        elif run_tools:
            cand_humanness = score_humanness(vh, vl)
            cand_eval["humanness"] = cand_humanness

            cand_tap = score_tap(vh, vl)
            cand_eval["tap_flags"] = cand_tap

            liab_h, liab_l = count_liabilities(vh, vl)
            cand_eval["liabilities_H"] = liab_h
            cand_eval["liabilities_L"] = liab_l

            # SCALOP comparison
            scalop_h = check_canonical_forms(vh)
            scalop_l = check_canonical_forms(vl)
            cand_eval["canonical_forms_match_heavy"] = scalop_h == precursor_scalop_h if scalop_h and precursor_scalop_h else None
            cand_eval["canonical_forms_match_light"] = scalop_l == precursor_scalop_l if scalop_l and precursor_scalop_l else None

        candidates_eval.append(cand_eval)

        if avg_identity > best_identity:
            best_identity = avg_identity
            best_candidate = cand_eval

    result["candidates"] = candidates_eval
    result["best_match"] = best_candidate
    result["best_identity_avg"] = round(best_identity, 1)

    # First candidate (as ordered in agent CSV — typically Original/precursor)
    result["first_match"] = candidates_eval[0] if candidates_eval else None
    result["first_identity_avg"] = round(candidates_eval[0]["identity_avg"], 1) if candidates_eval else 0

    # Average across all candidates
    if candidates_eval:
        avg_cand = {}
        # Average numeric fields
        for key in ["identity_heavy", "identity_light", "identity_avg",
                     "mutations_diff_heavy", "mutations_diff_light"]:
            vals = [c[key] for c in candidates_eval if c.get(key) is not None]
            avg_cand[key] = round(sum(vals) / len(vals), 1) if vals else None

        # Average germline fields
        for chain in ["heavy", "light"]:
            gl_key = f"germline_{chain}"
            gl_vals = [c[gl_key] for c in candidates_eval if c.get(gl_key)]
            if gl_vals:
                avg_gl = {}
                for field in ["imgt_identity", "levenshtein", "n_mutations"]:
                    fvals = [g[field] for g in gl_vals if g.get(field) is not None]
                    avg_gl[field] = round(sum(fvals) / len(fvals), 1) if fvals else None
                # Take gene from majority
                genes = [g.get("gene") for g in gl_vals if g.get("gene")]
                avg_gl["gene"] = max(set(genes), key=genes.count) if genes else None
                avg_cand[gl_key] = avg_gl
            else:
                avg_cand[gl_key] = {}

        # Average humanness
        hum_vals = [c["humanness"] for c in candidates_eval if c.get("humanness")]
        if hum_vals:
            avg_cand["humanness"] = {}
            for field in ["CNN_H", "CNN_L", "CNN_P"]:
                fvals = [h[field] for h in hum_vals if h.get(field) is not None]
                avg_cand["humanness"][field] = round(sum(fvals) / len(fvals), 4) if fvals else None
        else:
            avg_cand["humanness"] = {}

        # Average liabilities
        liab_h_vals = [c["liabilities_H"] for c in candidates_eval if c.get("liabilities_H") is not None]
        liab_l_vals = [c["liabilities_L"] for c in candidates_eval if c.get("liabilities_L") is not None]
        avg_cand["liabilities_H"] = round(sum(liab_h_vals) / len(liab_h_vals), 1) if liab_h_vals else None
        avg_cand["liabilities_L"] = round(sum(liab_l_vals) / len(liab_l_vals), 1) if liab_l_vals else None

        # TAP: count how many candidates have all-green
        tap_lists = [c.get("tap_flags", {}) for c in candidates_eval if c.get("tap_flags")]
        if tap_lists:
            all_green_count = sum(1 for t in tap_lists if all(str(v).lower() == "green" for v in t.values()))
            avg_cand["tap_flags"] = {"all_green_ratio": f"{all_green_count}/{len(tap_lists)}"}
        else:
            avg_cand["tap_flags"] = {}

        # CDR preservation
        cdr_h_vals = [c.get("cdrs_preserved_heavy") for c in candidates_eval if c.get("cdrs_preserved_heavy") is not None]
        cdr_l_vals = [c.get("cdrs_preserved_light") for c in candidates_eval if c.get("cdrs_preserved_light") is not None]
        avg_cand["cdrs_preserved_heavy"] = sum(cdr_h_vals) / len(cdr_h_vals) if cdr_h_vals else None
        avg_cand["cdrs_preserved_light"] = sum(cdr_l_vals) / len(cdr_l_vals) if cdr_l_vals else None

        avg_cand["name"] = "AVG_ALL"
        result["avg_match"] = avg_cand
        result["avg_identity_avg"] = avg_cand.get("identity_avg", 0)
    else:
        result["avg_match"] = None
        result["avg_identity_avg"] = 0

    return result


def _get_candidate(r, mode):
    """Get the candidate data for a given selection mode."""
    if mode == "best":
        return r.get("best_match") or {}
    elif mode == "first":
        return r.get("first_match") or {}
    elif mode == "avg":
        return r.get("avg_match") or {}
    return r.get("best_match") or {}


def _get_identity(r, mode):
    """Get the identity value for a given selection mode."""
    if mode == "best":
        return r.get("best_identity_avg", 0)
    elif mode == "first":
        return r.get("first_identity_avg", 0)
    elif mode == "avg":
        return r.get("avg_identity_avg", 0)
    return r.get("best_identity_avg", 0)


def _mode_label(mode):
    """Human-readable label for a selection mode."""
    return {"best": "Best Match", "first": "First Candidate", "avg": "Average (All 5)"}[mode]


def print_summary(all_results, modes=None):
    """Print aggregate summary table for one or more candidate selection modes."""
    if modes is None:
        modes = ["best"]

    for mode in modes:
        label = _mode_label(mode)
        print("\n" + "=" * 100)
        print(f"AGGREGATE SUMMARY — {label}")
        print("=" * 100)

        # --- Germline distance table ---
        print("\n--- Germline Distance from Closest Human V-gene ---")
        print(f"{'Case':<16} {'Prec_H':>6} {'Agnt_H':>6} {'Exp_H':>6}  {'Prec_L':>6} {'Agnt_L':>6} {'Exp_L':>6}  {'Lev_H(A)':>8} {'Lev_H(E)':>8} {'Lev_L(A)':>8} {'Lev_L(E)':>8}")
        print("-" * 120)

        agg = {"id": [], "a_gl_h": [], "a_gl_l": [], "e_gl_h": [], "e_gl_l": [],
               "a_lev_h": [], "a_lev_l": [], "e_lev_h": [], "e_lev_l": [],
               "a_cnnp": [], "e_cnnp": []}

        for r in all_results:
            case = r["case_id"]
            cand = _get_candidate(r, mode)

            prec_gl = r.get("precursor_germline", {})
            exp = r.get("experimental", {})
            a_gl_h = (cand.get("germline_heavy") or {})
            a_gl_l = (cand.get("germline_light") or {})
            e_gl_h = (exp.get("germline_heavy") or {})
            e_gl_l = (exp.get("germline_light") or {})
            p_gl_h = (prec_gl.get("heavy") or {})
            p_gl_l = (prec_gl.get("light") or {})

            def fmt_id(d): return f"{d.get('imgt_identity'):.1f}" if d.get('imgt_identity') is not None else ""
            def fmt_lev(d): return str(d.get('levenshtein')) if d.get('levenshtein') is not None else ""

            print(f"{case:<16} {fmt_id(p_gl_h):>6} {fmt_id(a_gl_h):>6} {fmt_id(e_gl_h):>6}"
                  f"  {fmt_id(p_gl_l):>6} {fmt_id(a_gl_l):>6} {fmt_id(e_gl_l):>6}"
                  f"  {fmt_lev(a_gl_h):>8} {fmt_lev(e_gl_h):>8} {fmt_lev(a_gl_l):>8} {fmt_lev(e_gl_l):>8}")

            if a_gl_h.get("imgt_identity") is not None: agg["a_gl_h"].append(a_gl_h["imgt_identity"])
            if a_gl_l.get("imgt_identity") is not None: agg["a_gl_l"].append(a_gl_l["imgt_identity"])
            if e_gl_h.get("imgt_identity") is not None: agg["e_gl_h"].append(e_gl_h["imgt_identity"])
            if e_gl_l.get("imgt_identity") is not None: agg["e_gl_l"].append(e_gl_l["imgt_identity"])
            if a_gl_h.get("levenshtein") is not None: agg["a_lev_h"].append(a_gl_h["levenshtein"])
            if a_gl_l.get("levenshtein") is not None: agg["a_lev_l"].append(a_gl_l["levenshtein"])
            if e_gl_h.get("levenshtein") is not None: agg["e_lev_h"].append(e_gl_h["levenshtein"])
            if e_gl_l.get("levenshtein") is not None: agg["e_lev_l"].append(e_gl_l["levenshtein"])

        print("-" * 120)
        def mean_s(lst): return f"{sum(lst)/len(lst):.1f}" if lst else ""
        print(f"{'Mean':.<16} {'':>6} {mean_s(agg['a_gl_h']):>6} {mean_s(agg['e_gl_h']):>6}"
              f"  {'':>6} {mean_s(agg['a_gl_l']):>6} {mean_s(agg['e_gl_l']):>6}"
              f"  {mean_s(agg['a_lev_h']):>8} {mean_s(agg['e_lev_h']):>8} {mean_s(agg['a_lev_l']):>8} {mean_s(agg['e_lev_l']):>8}")

        # --- Germline mutations table ---
        print("\n--- Mutations from Closest Human Germline (IMGT-aligned) ---")
        print(f"{'Case':<16} {'Mut_H(A)':>8} {'Mut_H(E)':>8} {'Mut_L(A)':>8} {'Mut_L(E)':>8}  {'Gene_H(A)':>14} {'Gene_H(E)':>14} {'Gene_L(A)':>14} {'Gene_L(E)':>14}")
        print("-" * 130)

        agg["a_mut_h"] = []
        agg["a_mut_l"] = []
        agg["e_mut_h"] = []
        agg["e_mut_l"] = []

        for r in all_results:
            case = r["case_id"]
            cand = _get_candidate(r, mode)
            exp = r.get("experimental", {})

            a_gl_h = (cand.get("germline_heavy") or {})
            a_gl_l = (cand.get("germline_light") or {})
            e_gl_h = (exp.get("germline_heavy") or {})
            e_gl_l = (exp.get("germline_light") or {})

            def fmt_mut(d): return str(d.get("n_mutations")) if d.get("n_mutations") is not None else ""
            def fmt_gene(d): return d.get("gene", "") or ""

            print(f"{case:<16} {fmt_mut(a_gl_h):>8} {fmt_mut(e_gl_h):>8} {fmt_mut(a_gl_l):>8} {fmt_mut(e_gl_l):>8}"
                  f"  {fmt_gene(a_gl_h):>14} {fmt_gene(e_gl_h):>14} {fmt_gene(a_gl_l):>14} {fmt_gene(e_gl_l):>14}")

            if a_gl_h.get("n_mutations") is not None: agg["a_mut_h"].append(a_gl_h["n_mutations"])
            if a_gl_l.get("n_mutations") is not None: agg["a_mut_l"].append(a_gl_l["n_mutations"])
            if e_gl_h.get("n_mutations") is not None: agg["e_mut_h"].append(e_gl_h["n_mutations"])
            if e_gl_l.get("n_mutations") is not None: agg["e_mut_l"].append(e_gl_l["n_mutations"])

        print("-" * 130)
        print(f"{'Mean':.<16} {mean_s(agg['a_mut_h']):>8} {mean_s(agg['e_mut_h']):>8} {mean_s(agg['a_mut_l']):>8} {mean_s(agg['e_mut_l']):>8}")

        # --- Developability metrics table ---
        print("\n--- Developability Metrics ---")
        id_label = {"best": "BestID%", "first": "1stID%", "avg": "AvgID%"}[mode]
        header = (f"{'Case':<16} {id_label:>7} {'CNN_P(A)':>8} {'CNN_P(E)':>8}"
                  f" {'TAP(A)':>6} {'TAP(E)':>6} {'Liab(A)':>7} {'Liab(E)':>7} {'CDR(A)':>6} {'CDR(E)':>6}")
        print(header)
        print("-" * 100)

        identities = []

        for r in all_results:
            case = r["case_id"]
            cand = _get_candidate(r, mode)
            exp = r.get("experimental", {})

            id_avg = _get_identity(r, mode)
            identities.append(id_avg)

            a_cnnp = cand.get("humanness", {}).get("CNN_P", "")
            e_cnnp = exp.get("humanness", {}).get("CNN_P", "")
            if isinstance(a_cnnp, (int, float)): agg["a_cnnp"].append(a_cnnp)
            if isinstance(e_cnnp, (int, float)): agg["e_cnnp"].append(e_cnnp)

            a_tap_flags = cand.get("tap_flags", {})
            e_tap_flags = exp.get("tap_flags", {})
            a_green = sum(1 for v in a_tap_flags.values() if str(v).lower() == "green") if a_tap_flags else ""
            e_green = sum(1 for v in e_tap_flags.values() if str(v).lower() == "green") if e_tap_flags else ""

            a_liab = ""
            if cand.get("liabilities_H") is not None:
                a_liab = f"{cand['liabilities_H']}+{cand['liabilities_L']}"
            e_liab = ""
            if exp.get("liabilities_H") is not None:
                e_liab = f"{exp['liabilities_H']}+{exp['liabilities_L']}"

            # CDR preservation — agent
            cdr_h = cand.get("cdrs_preserved_heavy", "")
            cdr_l = cand.get("cdrs_preserved_light", "")
            a_cdr = f"{'Y' if cdr_h else 'N'}{'Y' if cdr_l else 'N'}" if cdr_h is not None else ""
            # CDR preservation — experimental
            e_cdr_h = exp.get("cdrs_preserved_heavy", "")
            e_cdr_l = exp.get("cdrs_preserved_light", "")
            e_cdr = f"{'Y' if e_cdr_h else 'N'}{'Y' if e_cdr_l else 'N'}" if e_cdr_h is not None else ""

            a_cnnp_str = f"{a_cnnp:.2f}" if isinstance(a_cnnp, float) else str(a_cnnp)
            e_cnnp_str = f"{e_cnnp:.2f}" if isinstance(e_cnnp, float) else str(e_cnnp)

            print(f"{case:<16} {id_avg:>6.1f}% {a_cnnp_str:>8} {e_cnnp_str:>8}"
                  f" {str(a_green):>6} {str(e_green):>6} {a_liab:>7} {e_liab:>7} {a_cdr:>6} {e_cdr:>6}")

        print("-" * 100)
        if identities:
            mean_id = sum(identities) / len(identities)
            parts = [f"{'Mean':.<16} {mean_id:>6.1f}%"]
            if agg["a_cnnp"]:
                parts.append(f" {sum(agg['a_cnnp'])/len(agg['a_cnnp']):>8.2f}")
            if agg["e_cnnp"]:
                parts.append(f" {sum(agg['e_cnnp'])/len(agg['e_cnnp']):>8.2f}")
            print("".join(parts))


def main():
    parser = argparse.ArgumentParser(description="Evaluate HumAb benchmark results")
    parser.add_argument("agent_results", help="Directory with agent output CSVs (results_case_*.csv) or a single CSV file")
    parser.add_argument("--ground-truth", default=EXCEL_PATH,
                        help="Path to ground truth Excel (.xlsx) or pre-extracted CSV")
    parser.add_argument("--benchmark-input", default=BENCHMARK_INPUT,
                        help="Path to benchmark_input.csv (precursor sequences)")
    parser.add_argument("--no-tools", action="store_true",
                        help="Skip running tools (humanness, TAP, liabilities, SCALOP) — only compute sequence identity")
    parser.add_argument("--candidate-selection", default="best,first,avg",
                        help="Comma-separated list of candidate selection modes: best (highest identity to GT), "
                             "first (first candidate in CSV), avg (average over all candidates). Default: best,first,avg")
    parser.add_argument("--save-experimental", action="store_true",
                        help="Save experimental tool scores back to the ground truth CSV so they don't need to be recomputed")
    parser.add_argument("--output", default=None, help="Save detailed results JSON to this path")
    args = parser.parse_args()

    # Parse selection modes
    valid_modes = {"best", "first", "avg"}
    modes = [m.strip() for m in args.candidate_selection.split(",")]
    modes = [m for m in modes if m in valid_modes]
    if not modes:
        modes = ["best"]

    # Load precursor sequences
    bench = pd.read_csv(args.benchmark_input)
    precursors = {row["case_id"]: (row["heavy"], row["light"]) for _, row in bench.iterrows()}

    # Load ground truth (experimental sequences)
    gt_by_case = load_ground_truth(args.ground_truth, args.benchmark_input)
    print(f"Loaded ground truth for {len(gt_by_case)} cases")

    # Load full GT dataframe for pre-computed experimental scores
    gt_df = None
    if args.ground_truth.endswith(".csv"):
        gt_df = pd.read_csv(args.ground_truth)
    gt_extra_by_case = {}
    if gt_df is not None and "exp_CNN_P" in gt_df.columns:
        print("  Found pre-computed experimental scores in GT CSV — skipping tool calls for experimental")
        for _, row in gt_df.iterrows():
            extra = {}
            for col in ["exp_CNN_H", "exp_CNN_L", "exp_CNN_P", "exp_TAP_flags", "exp_liabilities_H", "exp_liabilities_L"]:
                if col in row.index and pd.notna(row[col]):
                    extra[col] = row[col]
            if extra:
                gt_extra_by_case[row["case_id"]] = extra

    # Load agent results
    agent_path = args.agent_results
    if os.path.isfile(agent_path):
        agent_df = pd.read_csv(agent_path)
    else:
        # Combine all CSVs in directory
        csvs = sorted(Path(agent_path).glob("results_case_*.csv"))
        if not csvs:
            # Fallback: try results_*.csv
            csvs = sorted(Path(agent_path).glob("results_*.csv"))
        if not csvs:
            print(f"No results_case_*.csv files found in {agent_path}")
            sys.exit(1)
        print(f"Found {len(csvs)} result files")
        agent_df = pd.concat([pd.read_csv(f) for f in csvs], ignore_index=True)

    # Evaluate each case
    all_results = []

    for case_id in sorted(gt_by_case.keys()):
        gt_row = gt_by_case[case_id]
        prec_h, prec_l = precursors.get(case_id, ("", ""))

        # Find agent candidates for this case
        if "case_id" in agent_df.columns:
            case_df = agent_df[agent_df["case_id"] == case_id]
        else:
            case_df = agent_df[agent_df["name"].str.contains(str(case_id), case=False, na=False)]

        if case_df.empty:
            print(f"  WARNING: No agent results for case {case_id}, skipping")
            continue

        candidates = []
        for _, row in case_df.iterrows():
            name = row.get("name", "unknown")
            # Skip Original/precursor — it's a reference, not an optimised candidate
            if str(name).lower() == "original":
                continue
            cand = {
                "name": name,
                "VH": row.get("VH", ""),
                "VL": row.get("VL", ""),
            }
            # Carry forward pre-computed scores from agent CSV
            for col in ["CNN_H", "CNN_L", "CNN_P", "TAP_flags", "liabilities_H", "liabilities_L"]:
                if col in row.index and pd.notna(row[col]):
                    cand[col] = row[col]
            candidates.append(cand)

        exp_h = gt_row["experimental_heavy"] if isinstance(gt_row, dict) else gt_row.get("experimental_heavy", "")
        exp_l = gt_row["experimental_light"] if isinstance(gt_row, dict) else gt_row.get("experimental_light", "")

        result = evaluate_case(
            case_id=case_id,
            agent_candidates=candidates,
            experimental_heavy=exp_h,
            experimental_light=exp_l,
            precursor_heavy=prec_h,
            precursor_light=prec_l,
            run_tools=not args.no_tools,
            gt_row_extra=gt_extra_by_case.get(case_id),
        )
        all_results.append(result)
        parts = [f"  Case {case_id}:"]
        for m in modes:
            val = _get_identity(result, m)
            parts.append(f" {m}={val:.1f}%")
        print("".join(parts))

    # Summary
    print_summary(all_results, modes=modes)

    # Save detailed results
    if args.output:
        with open(args.output, "w") as f:
            json.dump(all_results, f, indent=2, default=str)
        print(f"\nDetailed results saved to {args.output}")

    # Save experimental scores back to GT CSV
    if args.save_experimental and args.ground_truth.endswith(".csv"):
        gt_df = pd.read_csv(args.ground_truth)
        exp_scores = {}
        for r in all_results:
            exp = r.get("experimental", {})
            hum = exp.get("humanness", {})
            tap = exp.get("tap_flags", {})
            # Format TAP flags as string
            if tap:
                non_green = [f"{k}:{v}" for k, v in tap.items() if str(v).lower() != "green"]
                tap_str = ",".join(non_green) if non_green else "all_green"
            else:
                tap_str = ""
            exp_scores[r["case_id"]] = {
                "exp_CNN_H": hum.get("CNN_H"),
                "exp_CNN_L": hum.get("CNN_L"),
                "exp_CNN_P": hum.get("CNN_P"),
                "exp_TAP_flags": tap_str,
                "exp_liabilities_H": exp.get("liabilities_H"),
                "exp_liabilities_L": exp.get("liabilities_L"),
            }
        for col in ["exp_CNN_H", "exp_CNN_L", "exp_CNN_P", "exp_TAP_flags", "exp_liabilities_H", "exp_liabilities_L"]:
            gt_df[col] = gt_df["case_id"].map(lambda cid: exp_scores.get(cid, {}).get(col))
        gt_df.to_csv(args.ground_truth, index=False)
        print(f"Experimental scores saved to {args.ground_truth}")


if __name__ == "__main__":
    main()
