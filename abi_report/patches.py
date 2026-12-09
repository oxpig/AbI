"""Render TAP's developability flags as a page you can look at.

TAP reports five numbers and five colours. The numbers say how far an Fv sits
from the clinical-stage distribution; they do not say which residues put it
there. The residues are in the annotated model TAP writes beside each result,
so this renderer puts the two together: the flags against their own
thresholds, and the patch residues on the structure.

    python -m abi_report --patches outputs/.../tap_output_... -o patches.html

Read-only against the TAP output directory. The page is self-contained: the
structure, the residue annotation and the viewer library are all inlined, so
it opens from a file:// URL with no network and no server.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import abi_tap_annotation

from . import viewer_js

STATIC = Path(__file__).resolve().parent / "static"

#: TAP's own flag thresholds, calibrated on the variable regions of 934
#: post-Phase-I clinical-stage therapeutics. Read from the installed package
#: when it is importable, so the page can never disagree with the tool that
#: produced the numbers; the copy below is the fallback for a machine that has
#: a TAP output directory but not TAP itself.
FALLBACK_THRESHOLDS = {
    "L": (37, 43, 55, 63),
    "PSH": (95.68, 110.58, 168.23, 211.99),
    "PPC": (None, None, 1.13, 2.81),
    "PNC": (None, None, 1.538, 3.853),
    "SFvCSP": (-20.0, -5.8, None, None),
}

METRIC_NAMES = {
    "L": "Total CDR length",
    "PSH": "Patches of surface hydrophobicity",
    "PPC": "Patches of positive charge",
    "PNC": "Patches of negative charge",
    "SFvCSP": "Structural Fv charge symmetry parameter",
}


def thresholds() -> dict:
    """TAP's thresholds, from the package if it is installed."""
    try:
        from tap_developability.thresholds import THRESHOLDS
    except Exception:                       # noqa: BLE001 - fallback is the point
        return {k: dict(zip(("red_below", "amber_up_to",
                             "amber_from", "red_above"), v))
                for k, v in FALLBACK_THRESHOLDS.items()}
    out = {}
    for key, t in THRESHOLDS.items():
        finite = lambda x: None if x in (float("-inf"), float("inf")) else x  # noqa: E731
        out[key] = {"red_below": finite(t.red_below),
                    "amber_up_to": finite(t.amber_up_to),
                    "amber_from": finite(t.amber_from),
                    "red_above": finite(t.red_above)}
    return out


def read_results(output_dir: Path) -> dict:
    """The TAP results JSON from a single-entry or a batch run."""
    for pattern in ("TAP_Results_Multientry.json", "TAP_Results_*.json"):
        for path in sorted(output_dir.glob(pattern)):
            try:
                return json.loads(path.read_text())
            except ValueError:
                continue
    return {}


def metrics_for(entry: dict, limits: dict) -> list:
    """The five flagged metrics for one antibody, with their thresholds."""
    charge = entry.get("Hydrophobicity and Charge") or {}
    # TAP keys this by hydrophobicity scale index, as a string.
    scale = charge.get("0") or (next(iter(charge.values())) if charge else {})
    flags = entry.get("Flags") or {}
    values = {
        "L": entry.get("Total CDR Length"),
        "PSH": scale.get("Patch_Hydrophob_CDR"),
        "PPC": scale.get("Patch_Pos_Charge_CDR"),
        "PNC": scale.get("Patch_Neg_Charge_CDR"),
        "SFvCSP": scale.get("SFvCSP"),
    }
    out = []
    for key, name in METRIC_NAMES.items():
        if values.get(key) is None:
            continue
        row = {"key": key, "name": name, "value": values[key],
               "flag": flags.get(key, "grey")}
        row.update(limits.get(key, {}))
        out.append(row)
    return out


#: How many structures to inline before the rest go in table-only. A TAP batch
#: of forty would otherwise be a 60 MB page; the flags and the residue ledger
#: are what a comparison is read from, and they cost a few kB each.
DEFAULT_MAX_STRUCTURES = 25


#: Three-letter to one-letter, for the sequence strip under the structure.
#: Anything unrecognised shows as X rather than breaking the row.
AA3TO1 = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C", "GLN": "Q",
    "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I", "LEU": "L", "LYS": "K",
    "MET": "M", "PHE": "F", "PRO": "P", "SER": "S", "THR": "T", "TRP": "W",
    "TYR": "Y", "VAL": "V",
}


def _pos_num(position) -> int:
    """The numeric part of a residue position.

    TAP's annotation carries positions as strings, so sorting them as they
    come puts 100 between 1 and 11 and hands back a scrambled chain.
    """
    match = re.match(r"-?\d+", str(position).strip())
    return int(match.group()) if match else 0


def _seq_key(r):
    """Heavy chain first, then up the chain, so the strip reads H then L."""
    return (0 if r["chain"] == "H" else 1, r["chain"],
            _pos_num(r["position"]), str(r["position"]))


def build_one(name: str, model: dict, results: dict, limits: dict) -> dict:
    """One antibody's flags, counts and patch residues."""
    structure = model.get("model") or model["annotated_model"]
    rows = model["patches"]["residues"]
    scored = [r for r in rows if r["annotated"]]
    return {
        "name": name,
        "metrics": metrics_for(results.get(name) or {}, limits),
        "chains": sorted({r["chain"] for r in rows}),
        "counts": {
            "residues": len(rows), "scored": len(scored),
            "cdr": sum(1 for r in rows if r["cdr"]),
            "positive": sum(1 for r in scored if r["charge"] > 0),
            "negative": sum(1 for r in scored if r["charge"] < 0),
        },
        "payload": {
            "pdb": Path(structure).read_text(),
            "residues": [{"c": r["chain"], "i": r["position"], "n": r["residue"],
                          "cdr": r["cdr"], "q": r["charge"],
                          "h": round(r["hydrophobicity"], 3)} for r in scored],
            "cdr": [{"c": r["chain"], "i": r["position"]}
                    for r in rows if r["cdr"]],
            # Every residue, scored or not, so the page can show the whole
            # chain under the structure. The ledger lists only what TAP
            # scored, which is the CDR vicinity -- about a quarter of an Fv --
            # and that is no way to see where a patch sits in the sequence.
            "seq": [{"c": r["chain"], "i": r["position"],
                     "a": AA3TO1.get(str(r["residue"]).upper(), "X"),
                     "cdr": bool(r["cdr"]), "s": bool(r["annotated"])}
                    for r in sorted(rows, key=_seq_key)],
        },
    }


def _risk_key(ab: dict):
    """Worst-flagged first, so a batch opens on the antibody worth looking at."""
    flags = [m["flag"] for m in ab["metrics"]]
    return (-flags.count("red"), -flags.count("amber"), ab["name"])


def build_payload(output_dir, name=None,
                  max_structures=DEFAULT_MAX_STRUCTURES) -> dict:
    """Everything the page needs from one TAP output directory.

    A batch directory holds several antibodies and gives all of them, so the
    page can compare them; `name` narrows it to one. The structures are the
    only bulky part, so past `max_structures` an antibody keeps its flags and
    its residue ledger and loses only the 3D view.
    """
    output_dir = Path(output_dir)
    models = abi_tap_annotation.models_in(output_dir)
    if not models:
        raise FileNotFoundError(
            f"no annotated model under {output_dir}/Final_Models. TAP writes "
            "one on every successful run, so this run either failed at its "
            "modelling step or is not a TAP output directory.")
    if name is not None and name not in models:
        raise ValueError(f"{name} is not in this run. It holds: "
                         f"{', '.join(models)}")

    results = read_results(output_dir)
    limits = thresholds()
    names = [name] if name else list(models)
    antibodies = sorted(
        (build_one(n, models[n], results, limits) for n in names), key=_risk_key)

    dropped = []
    for ab in antibodies[max_structures:]:
        ab["payload"]["pdb"] = None
        dropped.append(ab["name"])

    return {
        "run": str(output_dir),
        "antibodies": antibodies,
        "dropped": dropped,
    }


def render(output_dir, out_path, name=None,
           max_structures=DEFAULT_MAX_STRUCTURES) -> Path:
    """Write the page. Returns where it went."""
    data = build_payload(output_dir, name, max_structures)
    template = (Path(__file__).resolve().parent / "templates"
                / "patches.html").read_text()
    viewer = viewer_js()
    page = (template
            .replace("/*VIEWER_LIBRARY*/", viewer)
            .replace("/*PATCH_DATA*/", json.dumps(data, separators=(",", ":"))))
    out_path = Path(out_path)
    out_path.write_text(page)
    return out_path
