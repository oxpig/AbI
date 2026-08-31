"""ANARCII — the ML successor to ANARCI v1. Alignment-free; also numbers
nanobodies (VHH), shark VNARs, TCRs, and truncated/engineered scaffolds that
v1 rejects."""

from abagent.core.numbering import CHAIN_TYPE_NAMES, IMGT_CDR1, IMGT_CDR2, IMGT_CDR3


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
