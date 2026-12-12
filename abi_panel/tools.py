"""Panels for one tool's output, outside a campaign run.

`show_results` opens a run directory. A tool called on its own -- Humatch on
one pair, TAP on three antibodies, the liability scan on a chain -- has no run
directory and no results table, but its output is the same kind of thing the
run viewer already draws. So each is turned into the run viewer's own data
shape and drawn by the same page, with only the views that output fills.

The readers are the ones the run viewer uses (`abi_report.patches` for TAP's
output); nothing here parses a tool's files a second way.
"""

from __future__ import annotations

from pathlib import Path

from abi_report import patches

from abi_panel import results

NOT_RUN = {"value": None, "state": "not run"}

#: Tools whose result opens a panel, and what each shows.
TOOL_VIEWS = {
    "humatch_classify": {"views": ["compare"], "display": "inline"},
    "run_tap": {"views": ["developability", "structure"], "display": "fullscreen",
                "color_by": "patches"},
    "check_liabilities": {"views": ["liabilities"], "display": "inline"},
}


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _row(name: str, humanness: dict | None = None, v_genes: str | None = None) -> dict:
    """A candidate row in the run viewer's shape, with what one tool measured."""
    humanness = humanness or {}
    return {
        "name": name,
        "is_parental": False,
        "humanness": {key: ({"value": humanness[key], "state": "ok"}
                            if humanness.get(key) is not None else dict(NOT_RUN))
                      for key in ("CNN_H", "CNN_L", "CNN_P")},
        "substitutions": {"VH": dict(NOT_RUN), "VL": dict(NOT_RUN)},
        "light_chain": dict(NOT_RUN),
        "light_chain_preserved": dict(NOT_RUN),
        "tap": {},
        "has_structure": False,
        "v_genes": v_genes,
    }


def _skeleton(title: str, rows: list, view: dict) -> dict:
    """The run viewer's data, empty apart from what a tool fills."""
    return {
        "run": "", "table": title, "other_tables": [],
        "thresholds": patches.thresholds(), "metric_names": patches.METRIC_NAMES,
        "tap_keys": list(results.TAP_KEYS), "tap_run": None,
        "candidates": rows, "developability": [], "structures": [],
        "structures_not_sent": [], "warnings": [],
        "mutations": {"rows": [], "parental": None,
                      "note": "No parental here, so nothing to compare against."},
        "files": [], "liabilities": None,
        "counts": {"candidates": len(rows), "with_structure": 0,
                   "humanness_at_pass": sum(
                       1 for r in rows
                       if (r["humanness"]["CNN_P"]["value"] or 0) >= results.HUMANNESS_GOOD),
                   "with_tap": 0, "structures_inlined": 0},
        "view": {"title": title, "views": view["views"], "color_by": view.get("color_by"),
                 "display": view["display"], "focus": None, "subset": None},
    }


def humatch(arguments: dict, result: dict) -> dict:
    """Humatch's three scores and its best V-genes, per pair."""
    entries = result.get("results") if result.get("mode") == "batch" else [result]
    rows = []
    for i, entry in enumerate(entries or []):
        name = entry.get("name") or (arguments.get("name") or
                                     ("query" if len(entries) == 1 else f"pair {i + 1}"))
        genes = " / ".join(g for g in (entry.get("v_gene_h"), entry.get("v_gene_l")) if g)
        rows.append(_row(str(name), {"CNN_H": _number(entry.get("cnn_h")),
                                     "CNN_L": _number(entry.get("cnn_l")),
                                     "CNN_P": _number(entry.get("cnn_p"))},
                         genes or None))
    data = _skeleton(f"Humatch · {len(rows)} pair{'' if len(rows) == 1 else 's'}",
                     rows, TOOL_VIEWS["humatch_classify"])
    if result.get("note"):
        data["warnings"].append(result["note"])
    return data


def tap(arguments: dict, result: dict) -> dict:
    """TAP's five flags with their values, and the patch map in 3D."""
    out_dir = result.get("output_dir")
    tap_payload = None
    data = None
    if out_dir and Path(out_dir).is_dir():
        tap_payload = patches.build_payload(Path(out_dir),
                                            max_structures=results.EMBED_MAX_STRUCTURES)
        results._trim_structures(tap_payload, results.EMBED_STRUCTURE_BYTES)
    names = [ab["name"] for ab in (tap_payload or {}).get("antibodies", [])]
    rows = [_row(name) for name in names]
    data = _skeleton(f"TAP · {len(rows)} antibod{'y' if len(rows) == 1 else 'ies'}",
                     rows, TOOL_VIEWS["run_tap"])
    data["tap_run"] = out_dir
    data["run"] = out_dir or ""
    if tap_payload is None:
        data["warnings"].append(f"TAP's output directory {out_dir!r} could not be read.")
        return data
    data["developability"] = results.developability(rows, tap_payload)
    structs = results.structures(rows, tap_payload)
    for struct in structs:
        struct["payload"].setdefault("paratope", {})
        struct["payload"].setdefault("flex", [])
    data["structures"] = structs
    data["structures_not_sent"] = list(tap_payload.get("dropped", []))
    data["counts"].update({
        "with_tap": sum(1 for d in data["developability"] if d["has_tap_run"]),
        "with_structure": len(structs),
        "structures_inlined": sum(1 for s in structs if s["payload"].get("pdb")),
    })
    if result.get("partial"):
        data["warnings"].append("TAP stopped part-way: " + str(result.get("error", "")))
    return data


def _motif(found: dict) -> dict:
    """One motif, with the IMGT region(s) its positions fall in."""
    positions = [str(p) for p in found.get("imgt_positions", [])]
    regions = []
    for position in positions:
        region = results._region(position)
        if region not in regions:
            regions.append(region)
    return {"motif": found.get("motif"), "positions": positions,
            "regions": regions,
            "in_cdr": any(r.startswith("CDR") for r in regions)}


def liabilities(arguments: dict, result: dict) -> dict:
    """The liability motifs found on one chain, with their IMGT positions."""
    data = _skeleton("Liabilities · " + str(result.get("chain_name")
                                            or arguments.get("chain_name") or "chain"),
                     [], TOOL_VIEWS["check_liabilities"])
    data["liabilities"] = {
        "chain": result.get("chain_name") or arguments.get("chain_name") or "Chain",
        "sequence": arguments.get("sequence") or "",
        "total": result.get("total_liabilities", 0),
        "assessment": result.get("assessment"),
        "items": [{"liability": item.get("liability"), "risk": item.get("risk"),
                   "motifs": [_motif(m) for m in item.get("motifs_found", [])]}
                  for item in result.get("liabilities", [])],
    }
    return data


BUILDERS = {"humatch_classify": humatch, "run_tap": tap, "check_liabilities": liabilities}


def build(tool: str, arguments: dict, result: dict) -> dict:
    """The panel data for one tool call, or a page that says why there is none."""
    if not result.get("success") and not result.get("partial"):
        data = _skeleton(tool, [], {"views": ["compare"], "display": "inline"})
        data["warnings"].append(f"{tool} failed: {result.get('error', 'no reason given')}")
        return data
    try:
        return BUILDERS[tool](arguments, result)
    except Exception as error:                 # noqa: BLE001 - shown, not raised
        # A TAP directory without its annotated model, say: the panel says
        # what it could not read rather than standing empty, and says it the
        # same way when it is built again after a restart.
        data = _skeleton(tool, [], {"views": ["compare"], "display": "inline"})
        data["warnings"].append(f"The {tool} output could not be read for the "
                                f"panel: {error}")
        return data
