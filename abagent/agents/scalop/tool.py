"""SCALOP — canonical CDR loop form assignment from sequence."""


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
