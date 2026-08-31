"""IMGT numbering constants and the shared ANARCI-parsing helper.

`_run_anarci_and_parse` is the one place that runs ANARCI and normalises its
output; nearly every agent that needs IMGT positions (liabilities, mutate,
anarci, humab's kappa/lambda decision) goes through it rather than calling
`anarci.anarci()` directly.
"""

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


def _get_region(pos):
    """Return the IMGT region name for a given position."""
    if pos in IMGT_CDR1: return "CDR1"
    if pos in IMGT_CDR2: return "CDR2"
    if pos in IMGT_CDR3: return "CDR3"
    return "Framework"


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
