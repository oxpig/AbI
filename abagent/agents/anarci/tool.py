"""ANARCI (v1, HMM-based) — antibody/TCR numbering, chain typing, CDR extraction."""

from abagent.core.numbering import (
    CHAIN_TYPE_NAMES,
    IMGT_CDR1,
    IMGT_CDR2,
    IMGT_CDR3,
    _run_anarci_and_parse,
)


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
