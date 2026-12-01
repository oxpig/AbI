"""Render a Run into a single self-contained report.html.

Everything the page needs - 3Dmol.js, the PDB coordinates, the risk calls - is
inlined, so the file works offline, survives being emailed, and can be archived
next to the run it describes. No server, no CDN, no PyMOL.

The colour scheme is imported from roles.py rather than restated here, so the
browser view and case_substitutions.pml cannot drift apart.
"""

from __future__ import annotations

import json
from pathlib import Path

from abai_report.roles import CATEGORY_COLORS, CATEGORY_LABELS, CATEGORY_ORDER
from abai_report.structure import CDR_POSITIONS, imgt_sequence, read_pdb_text, superpose

STATIC = Path(__file__).parent / "static"
TEMPLATES = Path(__file__).parent / "templates"

# Structures are the bulk of the page. A paired Fv is ~300 KB of PDB text, so a
# 40-candidate run lands around 12 MB - large but openable. Above this we keep the
# risk tables and drop the coordinates for the least risky candidates, and say so
# in the page rather than truncating silently.
DEFAULT_MAX_STRUCTURES = 40

# IMGT CDR definitions, matching structural_pipeline.py's CDRset.
CDR_RANGES = [(27, 38), (56, 65), (105, 117)]

# Metrics worth putting on screen, in display order. `good` says which direction
# is better, so the page can tint a value without hardcoding the semantics:
#   high  - larger is better (Humatch humanness)
#   low   - smaller is better (predicted error, liabilities, edits)
#   flag  - a green/amber/red word
#   plain - show as-is, no judgement
METRIC_SPECS = [
    ("CNN_H", "humanness H", "high", "Humatch CNN score, heavy chain"),
    ("CNN_L", "humanness L", "high", "Humatch CNN score, light chain"),
    ("CNN_P", "humanness pair", "high", "Humatch paired-chain score"),
    ("ABB_confidence", "ABB error", "low", "ABodyBuilder2 mean predicted error (A)"),
    ("liabilities_H", "liabilities H", "low", "sequence liability motifs, heavy"),
    ("liabilities_L", "liabilities L", "low", "sequence liability motifs, light"),
    ("mutations_from_original", "mutations", "plain", "substitutions vs the parental"),
    ("CDR_edits_H", "CDR edits H", "low", "substitutions inside heavy CDRs"),
    ("CDR_edits_L", "CDR edits L", "low", "substitutions inside light CDRs"),
    ("binding_risk", "binding risk", "flag", "reported binding risk"),
]

# Humatch treats these as the pass mark for "human-like"; used only for tinting.
HUMANNESS_GOOD = 0.9
HUMANNESS_POOR = 0.5


def _numeric(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _column_sort_key(pos):
    """Order alignment columns: heavy chain first, then IMGT position, then insertion."""
    chain, resseq, icode = pos
    return (0 if chain == "H" else 1, resseq, icode)


def build_alignment(sequences: dict) -> dict:
    """Turn {name: {(chain,resseq,icode): aa}} into aligned columns.

    IMGT numbering *is* the alignment: the same numbered position means the same
    structural position in every antibody, so the columns are just the sorted
    union of positions. Where IMGT deletes a position in a shorter loop the
    residue is simply absent and the column shows a gap - which is exactly the
    behaviour wanted, and is why no alignment algorithm is involved.
    """
    positions = sorted({p for seq in sequences.values() for p in seq}, key=_column_sort_key)
    return {
        "columns": [
            {
                "chain": c,
                "imgt": r,
                "ins": i,
                "cdr": r in CDR_POSITIONS,
                "label": f"{c}{r}{i}",
            }
            for c, r, i in positions
        ],
        "rows": {
            name: "".join(seq.get(p, "-") for p in positions)
            for name, seq in sequences.items()
        },
    }


def _variant_payload(variant, structure_text, rmsd, fit_note) -> dict:
    """One candidate, flattened for the page's JSON blob."""
    risk = variant.risk
    subs = []
    if risk is not None:
        for s in risk.sorted_substitutions():
            subs.append(
                {
                    "chain": s.chain,
                    "imgt": s.imgt,
                    "ins": s.insertion,
                    "ref": s.ref,
                    "new": s.new,
                    "role": s.role,
                    "risky": s.risky,
                    "cat": s.category,
                    "label": s.label,
                    "sev": s.severity,
                    "props": s.props,
                }
            )

    metrics = {}
    for key, label, good, _tip in METRIC_SPECS:
        if key not in variant.metrics:
            continue
        raw = variant.metrics[key]
        metrics[key] = {"raw": str(raw), "num": _numeric(raw), "good": good}

    return {
        "name": variant.name,
        "subs": subs,
        "counts": risk.counts() if risk else {c: 0 for c in CATEGORY_ORDER},
        "n_critical": risk.n_critical if risk else 0,
        # structural_pipeline.py's own ranking key: interface x3, cdr x2.
        "crit_risk": risk.crit_risk if risk else 0,
        "risk_score": risk.risk_score if risk else 0,
        "metrics": metrics,
        "tap": variant.tap_flags,
        "has_risk": risk is not None,
        "is_parental": variant.is_parental,
        "pdb": structure_text,
        "rmsd": rmsd,
        "fit_note": fit_note,
    }


def resolve_reference(run, ref_name=None, ref_pdb_name=None, parental_pdb=None):
    """Decide which variant and which structure everything is measured against.

    This must match the reference structural_pipeline.py used, or the page shows
    risk categories counted from one baseline next to sequence differences counted
    from another. The pipeline records it as REF_NAME in the config beside its
    roles.json - typically `optimized_seed`, not `parental` (which several cases
    exclude outright as a murine humanness reference).
    """
    from abai_report.run import _normalize, _run_boundary

    ref_variant = None
    if ref_name:
        key = _normalize(ref_name)
        ref_variant = next((v for v in run.variants if _normalize(v.name) == key), None)
    if ref_variant is None:
        ref_variant = run.parental

    if parental_pdb is None:
        if ref_variant is not None and ref_variant.pdb_path is not None:
            parental_pdb = ref_variant.pdb_path
        elif ref_pdb_name:
            # The config's absolute server path will not exist here; find the file
            # by name inside this run instead.
            hits = sorted(_run_boundary(run.results_csv, run.root).rglob(ref_pdb_name))
            parental_pdb = hits[0] if hits else None

    return ref_variant, parental_pdb


def build_payload(
    run,
    max_structures=DEFAULT_MAX_STRUCTURES,
    parental_pdb=None,
    ref_name=None,
    ref_pdb_name=None,
) -> dict:
    """Assemble everything the page renders, deciding which structures to inline.

    When a reference structure is available every candidate is superposed onto it,
    so the overlay is meaningful; the reference itself is embedded once.
    """
    ref_variant, parental_pdb = resolve_reference(
        run, ref_name=ref_name, ref_pdb_name=ref_pdb_name, parental_pdb=parental_pdb
    )
    ref_key = ref_variant.name if ref_variant is not None else None

    parental_text = read_pdb_text(parental_pdb) if parental_pdb else None

    # Lowest risk first, matching structural_pipeline.py's selection key. This is
    # also the order the size cap truncates from, so when coordinates have to be
    # dropped the candidates most likely to be chosen are the ones kept.
    ordered = sorted(
        run.variants,
        key=lambda v: (
            v.name == ref_key,  # the reference is not a candidate - list it last
            v.risk.n_critical if v.risk else 1e9,
            v.risk.crit_risk if v.risk else 1e9,
            v.risk.risk_score if v.risk else 1e9,
            v.name,
        ),
    )

    with_pdb = [v for v in ordered if v.pdb_path is not None and v.name != ref_key]
    inlined = {id(v) for v in with_pdb[:max_structures]}

    variants, n_fitted = [], 0
    # IMGT-numbered sequences, read off the structures - no ANARCI needed.
    sequences = {}
    if parental_pdb is not None:
        parental_seq = imgt_sequence(parental_pdb)
        if parental_seq:
            sequences[ref_key or "reference"] = parental_seq

    for v in ordered:
        text, rmsd, note = None, None, None
        if id(v) in inlined:
            if parental_pdb is not None:
                fit = superpose(v.pdb_path, parental_pdb)
                if fit is not None:
                    text, rmsd, note = fit.pdb_text, fit.rmsd, fit.note
                    if fit.rmsd is not None:
                        n_fitted += 1
            if text is None:
                text = read_pdb_text(v.pdb_path)
            # Numbering comes from the original file; superposition moves
            # coordinates but never renumbers.
            seq = imgt_sequence(v.pdb_path)
            if seq:
                sequences[v.name] = seq
        variants.append(_variant_payload(v, text, rmsd, note))

    return {
        "label": run.label,
        "results_csv": str(run.results_csv),
        "structure_dir": str(run.structure_dir) if run.structure_dir else None,
        "variants": variants,
        "parental_pdb": parental_text,
        "parental_name": ref_key,
        "align": build_alignment(sequences) if sequences else None,
        "n_variants": len(run.variants),
        "n_structures": len(with_pdb),
        "n_inlined": len(inlined),
        "n_dropped": len(with_pdb) - len(inlined),
        "n_fitted": n_fitted,
        "warnings": list(run.warnings),
        "colors": CATEGORY_COLORS,
        "labels": CATEGORY_LABELS,
        "order": list(CATEGORY_ORDER),
        "cdr_ranges": CDR_RANGES,
        "metric_specs": [
            {"key": k, "label": lb, "good": g, "tip": t} for k, lb, g, t in METRIC_SPECS
        ],
        "humanness_good": HUMANNESS_GOOD,
        "humanness_poor": HUMANNESS_POOR,
    }


def render(
    run,
    out_path,
    max_structures=DEFAULT_MAX_STRUCTURES,
    parental_pdb=None,
    ref_name=None,
    ref_pdb_name=None,
):
    """Write report.html for `run` and return its path."""
    from jinja2 import Environment, FileSystemLoader, select_autoescape

    payload = build_payload(
        run,
        max_structures=max_structures,
        parental_pdb=parental_pdb,
        ref_name=ref_name,
        ref_pdb_name=ref_pdb_name,
    )

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("report.html.j2")

    html = template.render(
        data=payload,
        data_json=json.dumps(payload),
        mol_js=(STATIC / "3Dmol-min.js").read_text(errors="ignore"),
    )

    out_path = Path(out_path)
    out_path.write_text(html, encoding="utf-8")
    return out_path
