"""The data behind the results panel, read from a run directory.

Nothing here parses a results file or a TAP threshold of its own: discovery,
the variant tables, the substitution roles and TAP's own thresholds all come
from `abi_report`, which the HTML reports already use. A second parser would
be a second set of numbers to disagree with the first.

What this module adds is the shape the panel wants -- candidates side by
side, each metric carrying whether it was measured at all -- and the rule
that a run directory must sit inside AbI's outputs folder.
"""

from __future__ import annotations

from pathlib import Path

from abi_report import patches, run as run_module

HERE = Path(__file__).resolve().parent.parent
OUTPUTS = HERE / "outputs"

#: Humatch's pass mark, the same figure the HTML report tints against.
HUMANNESS_GOOD = 0.9


class NotAllowed(ValueError):
    """A path the panel will not read."""


def resolve_run_dir(raw: str) -> Path:
    """The run directory, or a refusal.

    The panel reads whatever it is pointed at and serves it to a page, so the
    path is checked rather than trusted: it must be a directory, and it must
    resolve to somewhere inside AbI's outputs folder. `resolve()` is what
    makes `../` and a symlink out of the tree fail here instead of succeeding
    quietly.
    """
    if not str(raw).strip():
        raise NotAllowed("no run directory given")
    path = Path(raw).expanduser()
    if not path.is_absolute():
        # A relative path is whatever the caller is looking at -- usually the
        # run directory's own name, sometimes a path from the repository root.
        here = path.resolve()
        path = here if here.is_dir() else (OUTPUTS / path).resolve()
    path = path.resolve()
    outputs = OUTPUTS.resolve()
    if not path.is_dir():
        raise NotAllowed(f"not a directory: {path}")
    if path != outputs and outputs not in path.parents:
        raise NotAllowed(
            f"the panel only opens run directories under {outputs}, and "
            f"{path} is not one of them")
    return path


def _number(value):
    try:
        return round(float(value), 3)
    except (TypeError, ValueError):
        return None


def _metric(variant, column):
    """One measurement, carrying the difference between low and not measured.

    A missing TAP column and a TAP column reading green are not the same
    thing, and a panel that renders both as an empty cell is worse than no
    panel: the user reads the blank as a pass.
    """
    if column not in variant.metrics:
        return {"value": None, "state": "not run"}
    value = variant.metrics[column]
    number = _number(value)
    return {"value": number if number is not None else str(value),
            "state": "ok"}


def _substitutions(variant, parental):
    """Substitutions per chain against the parental, where that is countable.

    Equal-length chains are compared position by position, which is what
    humanization produces. Where the lengths differ the honest answer is that
    this needs an alignment, not a number that happens to be wrong.
    """
    out = {}
    for chain, mine, theirs in (("VH", variant.vh, parental.vh if parental else None),
                                ("VL", variant.vl, parental.vl if parental else None)):
        if not mine or not theirs:
            out[chain] = {"value": None, "state": "not run"}
        elif len(mine) != len(theirs):
            out[chain] = {"value": None, "state": "needs alignment"}
        else:
            out[chain] = {"value": sum(1 for a, b in zip(mine, theirs) if a != b),
                          "state": "ok"}
    return out


def _light_chain_type(variant):
    """Kappa or lambda, if the run recorded it.

    It is not in any results schema AbI writes, and it is not something to
    guess from the sequence: that is ANARCI's answer, and the panel renders
    what a run produced rather than running a tool of its own. So it reads
    whichever column a run happened to carry, and otherwise says so.
    """
    for column in ("light_chain_type", "L_type", "chain_type_L", "isotype_L"):
        if column in variant.metrics:
            return {"value": str(variant.metrics[column]), "state": "ok"}
    return {"value": None, "state": "not run"}


def _informativeness(run):
    """How much a results table actually measured, for choosing between them."""
    columns = {key for variant in run.variants for key in variant.metrics}
    return (len(columns & set(run_module.KNOWN_METRICS)),
            run.n_with_structure, len(run.variants))


def candidates(run) -> list:
    """Every variant in one results table, as the Compare tab shows them."""
    parental = run.parental
    rows = []
    for variant in run.variants:
        light = _light_chain_type(variant)
        rows.append({
            "name": variant.name,
            "is_parental": variant.is_parental,
            "humanness": {key: _metric(variant, key)
                          for key in ("CNN_H", "CNN_L", "CNN_P")},
            "substitutions": _substitutions(variant, parental),
            "light_chain": light,
            "light_chain_preserved": (
                {"value": None, "state": "not run"} if light["state"] != "ok"
                or parental is None
                else {"value": light["value"]
                      == _light_chain_type(parental).get("value"),
                      "state": "ok"}),
            "tap": {key: _metric(variant, key) for key in run_module.TAP_COLS},
            "has_structure": variant.pdb_path is not None,
        })
    # The parental is the baseline, not a candidate, so it sits at the end;
    # otherwise the strongest pair first, since that is what gets picked.
    rows.sort(key=lambda r: (r["is_parental"],
                             -(r["humanness"]["CNN_P"]["value"] or 0),
                             r["name"]))
    return rows


def build(run_dir, table: str | None = None) -> dict:
    """Everything the panel needs from one run directory.

    A run can hold several results tables; the one with the most structures
    wins, as it does for the HTML report, and the others are named so the
    page can say that a choice was made.
    """
    run_dir = resolve_run_dir(run_dir)
    found = run_module.discover(run_dir)
    if not found:
        raise NotAllowed(
            f"no results table under {run_dir}. A table is a CSV with a "
            "`name` column and VH or VL; this directory has none, so there "
            "is nothing to compare.")
    if table:
        chosen = next((r for r in found if table in r.label), found[0])
    else:
        # Measurements first, structures second. A selection run writes
        # several tables over the same candidates and only one of them
        # carries the humanness and TAP columns; picking by structure count
        # alone lands on a table where every cell reads "not run".
        chosen = max(found, key=_informativeness)

    rows = candidates(chosen)
    return {
        "run": str(run_dir),
        "table": chosen.label,
        "other_tables": [r.label for r in found if r is not chosen],
        "thresholds": patches.thresholds(),
        "metric_names": patches.METRIC_NAMES,
        "candidates": rows,
        "counts": {
            "candidates": len(rows),
            "with_structure": sum(1 for r in rows if r["has_structure"]),
            "humanness_at_pass": sum(
                1 for r in rows
                if (r["humanness"]["CNN_P"]["value"] or 0) >= HUMANNESS_GOOD),
        },
        "warnings": list(chosen.warnings),
    }


def summary(payload: dict) -> str:
    """The short text the model gets, instead of the table."""
    counts = payload["counts"]
    lines = [f"{counts['candidates']} candidates in {payload['table']}, "
             f"{counts['humanness_at_pass']} at or above CNN_P "
             f"{HUMANNESS_GOOD}, {counts['with_structure']} with a structure."]
    reds = [row["name"] for row in payload["candidates"]
            if any(m["value"] == "red" for m in row["tap"].values())]
    if reds:
        lines.append("Red TAP flag: " + ", ".join(reds[:6])
                     + ("…" if len(reds) > 6 else "") + ".")
    missing = [key for key in ("CNN_P", "TAP_PSH")
               if all(row["tap"].get(key, row["humanness"].get(key, {}))
                      .get("state") == "not run"
                      for row in payload["candidates"])]
    if missing:
        lines.append("Not run for any candidate: " + ", ".join(missing) + ".")
    lines += [f"! {w}" for w in payload["warnings"]]
    return " ".join(lines)
