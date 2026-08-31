"""Apply IMGT-numbered point mutations to a sequence."""

import re

from abagent.core.numbering import _run_anarci_and_parse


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
