"""
Validate generated antibody sequences from Level 2 optimization.

Checks:
1. ANARCI numbering (is it a valid antibody?)
2. HuMatch humanness scores
3. TAP developability scores
4. CDR extraction and similarity to original
5. Handles multiple candidates
"""

import sys
import json
import re
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from claude_agent import execute_humatch_classify, execute_run_tap

# Output directory
OUTPUT_DIR = Path(__file__).parent.parent / "validation_results"


def validate_with_anarci(sequence: str, chain_type: str = "H") -> dict:
    """Check if ANARCI can number the sequence (validates it's a real antibody)."""
    try:
        from anarci import anarci

        results = anarci([('seq', sequence)], scheme='imgt', output=False)

        if not results or not results[0] or results[0][0] is None:
            return {"valid": False, "error": "ANARCI could not number sequence"}

        # results[0] = list of domain hits for first sequence
        # Each domain hit is (numbering_list, start_idx, end_idx)
        # numbering_list = [((pos, insertion), aa), ...]
        domain_hits = results[0][0]
        if not domain_hits:
            return {"valid": False, "error": "ANARCI found no domains"}

        # Get first domain hit - it's a tuple: (numbering_list, start, end)
        first_hit = domain_hits[0]
        if isinstance(first_hit, tuple) and len(first_hit) >= 1:
            numbering_entries = first_hit[0]  # The list of ((pos, ins), aa)
        else:
            return {"valid": False, "error": "Unexpected ANARCI result structure"}

        # Build numbered dict from entries: [((pos_num, insertion), aa), ...]
        numbered = {}
        for entry in numbering_entries:
            if not isinstance(entry, (tuple, list)) or len(entry) != 2:
                continue
            pos_info, aa = entry
            if not isinstance(aa, str) or aa == '-':
                continue
            if isinstance(pos_info, tuple) and len(pos_info) >= 1:
                pos_num = pos_info[0]
                insertion = pos_info[1] if len(pos_info) > 1 else ' '
            elif isinstance(pos_info, int):
                pos_num = pos_info
                insertion = ' '
            else:
                continue
            key = f"{pos_num}{insertion}".strip()
            numbered[key] = aa

        if not numbered:
            return {"valid": False, "error": "ANARCI returned empty numbering"}

        # Get chain type from results[1] which contains alignment details
        # results[1][0] is a list of alignment info dicts for each sequence
        detected_chain = chain_type  # default to input
        try:
            alignment_info = results[1][0]
            if alignment_info and len(alignment_info) > 0:
                chain_info = alignment_info[0]
                if isinstance(chain_info, dict) and 'chain_type' in chain_info:
                    detected_chain = chain_info['chain_type']
        except (IndexError, TypeError, KeyError):
            pass  # keep default

        return {
            "valid": True,
            "chain_type": str(detected_chain),
            "numbered_positions": len(numbered),
            "numbering": numbered
        }

    except ImportError:
        return {"valid": False, "error": "ANARCI not installed"}
    except Exception as e:
        return {"valid": False, "error": str(e)}


def extract_cdrs_imgt(numbered: dict) -> dict:
    """Extract CDR sequences from IMGT-numbered dictionary."""
    # IMGT CDR definitions
    CDR1_POSITIONS = list(range(27, 39))  # 27-38
    CDR2_POSITIONS = list(range(56, 66))  # 56-65
    CDR3_POSITIONS = list(range(105, 118))  # 105-117

    def get_region(positions):
        seq = ""
        for pos in positions:
            # Check for insertions too
            for key, aa in numbered.items():
                key_num = int(re.match(r'\d+', key).group())
                if key_num == pos:
                    seq += aa
                    break
        return seq

    return {
        "CDR1": get_region(CDR1_POSITIONS),
        "CDR2": get_region(CDR2_POSITIONS),
        "CDR3": get_region(CDR3_POSITIONS)
    }


def compare_cdrs(original_cdrs: dict, optimized_cdrs: dict) -> dict:
    """Compare CDRs between original and optimized sequences."""
    comparison = {}

    for cdr_name in ["CDR1", "CDR2", "CDR3"]:
        orig = original_cdrs.get(cdr_name, "")
        opt = optimized_cdrs.get(cdr_name, "")

        if not orig or not opt:
            comparison[cdr_name] = {
                "original": orig,
                "optimized": opt,
                "identical": False,
                "error": "Missing CDR"
            }
            continue

        identical = orig == opt

        # Calculate similarity if not identical
        if not identical and len(orig) == len(opt):
            matches = sum(1 for a, b in zip(orig, opt) if a == b)
            similarity = round(100 * matches / len(orig), 1)
            mutations = [(i+1, orig[i], opt[i]) for i in range(len(orig)) if orig[i] != opt[i]]
        elif not identical:
            similarity = 0
            mutations = ["Length mismatch"]
        else:
            similarity = 100.0
            mutations = []

        comparison[cdr_name] = {
            "original": orig,
            "optimized": opt,
            "identical": identical,
            "similarity_percent": similarity if not identical else 100.0,
            "mutations": mutations
        }

    return comparison


def validate_sequence_pair(vh: str, vl: str, original_vh: str = None, original_vl: str = None) -> dict:
    """Validate a VH/VL pair with all checks."""
    result = {
        "vh_length": len(vh),
        "vl_length": len(vl),
        "validation": {},
        "humanness": {},
        "developability": {},
        "cdr_comparison": {}
    }

    # 1. ANARCI validation
    print("  Checking ANARCI numbering...")
    vh_anarci = validate_with_anarci(vh, "H")
    vl_anarci = validate_with_anarci(vl, "L")

    result["validation"]["VH"] = {
        "valid": vh_anarci["valid"],
        "error": vh_anarci.get("error"),
        "positions": vh_anarci.get("numbered_positions")
    }
    result["validation"]["VL"] = {
        "valid": vl_anarci["valid"],
        "error": vl_anarci.get("error"),
        "positions": vl_anarci.get("numbered_positions")
    }

    # 2. Humanness scores
    print("  Checking humanness scores...")
    humatch = execute_humatch_classify(heavy=vh, light=vl)
    if humatch.get("success"):
        result["humanness"] = {
            "cnn_h": humatch.get("cnn_h"),
            "cnn_l": humatch.get("cnn_l"),
            "cnn_p": humatch.get("cnn_p")
        }
    else:
        result["humanness"] = {"error": humatch.get("error")}

    # 3. Developability (TAP)
    print("  Checking developability (TAP)...")
    tap = execute_run_tap(heavy=vh, light=vl)
    if tap.get("success"):
        result["developability"] = tap.get("tap_results", {})
    else:
        result["developability"] = {"error": tap.get("error")}

    # 4. CDR comparison (if original provided)
    if original_vh and original_vl and vh_anarci["valid"] and vl_anarci["valid"]:
        print("  Comparing CDRs to original...")

        # Get original CDRs
        orig_vh_anarci = validate_with_anarci(original_vh, "H")
        orig_vl_anarci = validate_with_anarci(original_vl, "L")

        if orig_vh_anarci["valid"] and orig_vl_anarci["valid"]:
            orig_vh_cdrs = extract_cdrs_imgt(orig_vh_anarci["numbering"])
            orig_vl_cdrs = extract_cdrs_imgt(orig_vl_anarci["numbering"])
            opt_vh_cdrs = extract_cdrs_imgt(vh_anarci["numbering"])
            opt_vl_cdrs = extract_cdrs_imgt(vl_anarci["numbering"])

            result["cdr_comparison"]["VH"] = compare_cdrs(orig_vh_cdrs, opt_vh_cdrs)
            result["cdr_comparison"]["VL"] = compare_cdrs(orig_vl_cdrs, opt_vl_cdrs)

    return result


def validate_candidates(candidates: list, original_vh: str, original_vl: str) -> list:
    """Validate multiple candidate sequences."""
    results = []

    for i, candidate in enumerate(candidates):
        print(f"\nValidating candidate {i+1}/{len(candidates)}...")

        vh = candidate.get("VH", candidate.get("vh"))
        vl = candidate.get("VL", candidate.get("vl"))

        if not vh or not vl:
            results.append({
                "candidate_index": i,
                "error": "Missing VH or VL sequence"
            })
            continue

        validation = validate_sequence_pair(vh, vl, original_vh, original_vl)
        validation["candidate_index"] = i
        validation["vh_sequence"] = vh
        validation["vl_sequence"] = vl

        results.append(validation)

    return results


def validate_from_log(log_path: str, case_id: str = None) -> dict:
    """Validate sequences from a benchmark log file."""
    with open(log_path) as f:
        log_data = json.load(f)

    results = []

    for case_result in log_data.get("results", []):
        if case_id and case_result.get("case_id") != case_id:
            continue

        print(f"\n{'='*60}")
        print(f"Validating case: {case_result.get('case_id')}")
        print(f"{'='*60}")

        # Get original sequences
        original = case_result.get("starting_sequence", {})
        original_vh = original.get("VH")
        original_vl = original.get("VL")

        # Get agent's sequences
        agent_seqs = case_result.get("agent_sequences", {})

        if agent_seqs.get("VH") and agent_seqs.get("VL"):
            # Single candidate
            validation = validate_sequence_pair(
                agent_seqs["VH"],
                agent_seqs["VL"],
                original_vh,
                original_vl
            )
            validation["case_id"] = case_result.get("case_id")
            results.append(validation)
        else:
            results.append({
                "case_id": case_result.get("case_id"),
                "error": "No sequences extracted from agent response"
            })

    return {"validations": results}


def print_validation_summary(validation: dict):
    """Print a human-readable validation summary."""
    print("\n" + "="*60)
    print("VALIDATION SUMMARY")
    print("="*60)

    # ANARCI validity
    vh_valid = validation.get("validation", {}).get("VH", {}).get("valid", False)
    vl_valid = validation.get("validation", {}).get("VL", {}).get("valid", False)
    print(f"\nANARCI Valid: VH={'YES' if vh_valid else 'NO'}, VL={'YES' if vl_valid else 'NO'}")

    # Humanness
    humanness = validation.get("humanness", {})
    if "error" not in humanness:
        print(f"\nHumanness Scores:")
        print(f"  CNN_H (Heavy): {humanness.get('cnn_h', 'N/A')}")
        print(f"  CNN_L (Light): {humanness.get('cnn_l', 'N/A')}")
        print(f"  CNN_P (Paired): {humanness.get('cnn_p', 'N/A')}")
    else:
        print(f"\nHumanness: ERROR - {humanness.get('error')}")

    # Developability
    dev = validation.get("developability", {})
    if "error" not in dev:
        print(f"\nDevelopability: Available (check detailed results)")
    else:
        print(f"\nDevelopability: ERROR - {dev.get('error')}")

    # CDR comparison
    cdr_comp = validation.get("cdr_comparison", {})
    if cdr_comp:
        print(f"\nCDR Comparison:")
        for chain in ["VH", "VL"]:
            chain_cdrs = cdr_comp.get(chain, {})
            print(f"  {chain}:")
            for cdr_name in ["CDR1", "CDR2", "CDR3"]:
                cdr = chain_cdrs.get(cdr_name, {})
                if cdr.get("identical"):
                    print(f"    {cdr_name}: IDENTICAL")
                else:
                    sim = cdr.get("similarity_percent", "N/A")
                    print(f"    {cdr_name}: {sim}% similar")

    print("="*60)


def save_validation_results(results: dict, output_path: str = None) -> str:
    """Save validation results to JSON."""
    OUTPUT_DIR.mkdir(exist_ok=True)

    if output_path is None:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        output_path = OUTPUT_DIR / f"validation_{timestamp}.json"
    else:
        output_path = Path(output_path)

    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)

    return str(output_path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Validate antibody sequences")
    parser.add_argument("--log", "-l", type=str, help="Path to benchmark log file to validate")
    parser.add_argument("--case", "-c", type=str, help="Specific case ID to validate")
    parser.add_argument("--vh", type=str, help="VH sequence to validate")
    parser.add_argument("--vl", type=str, help="VL sequence to validate")
    parser.add_argument("--orig-vh", type=str, help="Original VH for CDR comparison")
    parser.add_argument("--orig-vl", type=str, help="Original VL for CDR comparison")
    parser.add_argument("--output", "-o", type=str, help="Output file path")

    args = parser.parse_args()

    if args.log:
        # Validate from log file
        results = validate_from_log(args.log, args.case)
        for v in results.get("validations", []):
            print_validation_summary(v)
        saved = save_validation_results(results, args.output)
        print(f"\nResults saved to: {saved}")

    elif args.vh and args.vl:
        # Validate single pair
        print("Validating sequence pair...")
        validation = validate_sequence_pair(
            args.vh,
            args.vl,
            args.orig_vh,
            args.orig_vl
        )
        print_validation_summary(validation)
        saved = save_validation_results({"validation": validation}, args.output)
        print(f"\nResults saved to: {saved}")

    else:
        print("Usage:")
        print("  Validate from log: python validate_sequences.py --log path/to/log.json")
        print("  Validate pair:     python validate_sequences.py --vh SEQUENCE --vl SEQUENCE")
        print("  With CDR compare:  python validate_sequences.py --vh SEQ --vl SEQ --orig-vh SEQ --orig-vl SEQ")
