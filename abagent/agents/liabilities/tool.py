"""Sequence liability scanning and safe-fix suggestion (regex-based, IMGT-aware)."""

import re

from abagent.core.liabilities_data import LIABILITIES, SAFE_FIXES
from abagent.core.numbering import CDRS_VERNIERS, _get_region, _run_anarci_and_parse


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
