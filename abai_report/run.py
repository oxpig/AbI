"""Discovery and parsing of ABagent run directories.

Run layouts under outputs/ are not uniform: nesting depth varies, result CSVs
carry a dozen different suffixes, and structure directories go by at least eight
different names (final_structures, structures_final, variant_structures,
results_pdb_structures, finalstruct, ...). So nothing here keys off a filename.

A CSV is a variant table if it *has the columns of one* - a `name` column plus at
least one of VH/VL. A structure directory is whichever sibling directory holds
the most PDBs whose names match that table's variants. Both are schema tests, not
name tests, which is what makes this work retroactively across old runs.

Anything unparseable is skipped with a warning rather than raising, so one broken
run never blocks a sweep over all of them.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

# A variant table must have these. Everything else is optional - schemas drift
# between runs (mut_from_ref vs mutations_from_original, TAP columns absent in
# structural-selection tables) and the report degrades panel by panel instead of
# refusing to render.
REQUIRED_ANY_SEQ = ("VH", "VL")
NAME_COL = "name"

# Columns the report knows how to display, in display order. Missing ones are
# dropped; unknown ones are carried through as extras.
KNOWN_METRICS = (
    "source",
    "CNN_H",
    "CNN_L",
    "CNN_P",
    "TAP_L",
    "TAP_PSH",
    "TAP_PPC",
    "TAP_PNC",
    "TAP_SFvCSP",
    "liabilities_H",
    "liabilities_L",
    "ABB_confidence",
    "mutations_from_original",
    "mut_from_ref",
    "mut_from_optimized",
    "CDR_edits_H",
    "CDR_edits_L",
    "binding_risk",
    "composite_score",
    "rank",
    "class",
)

TAP_COLS = ("TAP_L", "TAP_PSH", "TAP_PPC", "TAP_PNC", "TAP_SFvCSP")

# CSVs that pass the schema test but are inputs or intermediates, not results.
# Matched on stem, case-insensitive.
STEM_DENYLIST = re.compile(
    r"^(pool_|.*_in$|humatch_classify_results|manifest|.*vgene_region_mutations$)",
    re.IGNORECASE,
)

_LEADING_INDEX = re.compile(r"^\d+[_-]")
_NON_ALNUM = re.compile(r"[^a-z0-9]")


def _normalize(name: str) -> str:
    """Collapse a variant or PDB stem to a comparable key.

    Structure files are not named consistently against the CSV: the CSV says
    `parental` where the PDB says `01_Parental.pdb`, and `case15_v01` where an
    older run says `case15_V01`. Stripping a leading order index, casing and
    punctuation makes those three collapse to the same key.
    """
    key = _LEADING_INDEX.sub("", str(name).strip().lower())
    return _NON_ALNUM.sub("", key)


@dataclass
class Variant:
    """One row of a results table, optionally paired with a structure."""

    name: str
    vh: str | None
    vl: str | None
    metrics: dict = field(default_factory=dict)
    pdb_path: Path | None = None
    # Set by roles.attach_roles() when a roles.json is available for this run.
    risk: object = None

    @property
    def is_parental(self) -> bool:
        key = _normalize(self.name)
        source = str(self.metrics.get("source", "")).lower()
        return key in {"parental", "parent", "wt", "original"} or "parental" in source

    @property
    def tap_flags(self) -> dict:
        """TAP columns present in this row, as {column: green|amber|red}."""
        return {
            col: str(self.metrics[col]).strip().lower()
            for col in TAP_COLS
            if col in self.metrics and pd.notna(self.metrics[col])
        }


@dataclass
class Run:
    """One results table plus whatever structures and summary belong to it.

    A single directory can hold several independent result sets (results_case_15
    and results_case_15_altfix), so the unit is the CSV, not the directory.
    """

    results_csv: Path
    root: Path
    variants: list[Variant] = field(default_factory=list)
    structure_dir: Path | None = None
    summary_csv: Path | None = None
    log_path: Path | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        """Stable human-facing id, e.g. case15_ref_seed_2026-06-12/results_case_15."""
        try:
            rel = self.results_csv.relative_to(self.root.parent)
        except ValueError:
            rel = self.results_csv
        return str(rel.with_suffix("")).replace("\\", "/")

    @property
    def parental(self) -> Variant | None:
        return next((v for v in self.variants if v.is_parental), None)

    @property
    def n_with_structure(self) -> int:
        return sum(1 for v in self.variants if v.pdb_path is not None)


def _looks_like_variant_table(columns) -> bool:
    cols = set(columns)
    return NAME_COL in cols and any(c in cols for c in REQUIRED_ANY_SEQ)


def _read_variant_table(path: Path) -> pd.DataFrame | None:
    """Return the table if it is a variant table, else None."""
    if STEM_DENYLIST.match(path.stem):
        return None
    try:
        # Only the header is needed to decide, and some of these files are large.
        header = pd.read_csv(path, nrows=0)
    except Exception:
        return None
    if not _looks_like_variant_table(header.columns):
        return None
    try:
        return pd.read_csv(path)
    except Exception:
        return None


def _pdb_index(directory: Path) -> dict:
    """Map normalized stem -> PDB path for one directory (non-recursive)."""
    index = {}
    for pdb in directory.glob("*.pdb"):
        index.setdefault(_normalize(pdb.stem), pdb)
    return index


def _run_boundary(csv_path: Path, root: Path) -> Path:
    """The top-level run directory this CSV belongs to.

    Structure search must never leave it. Sibling runs under outputs/ hold PDBs
    with the same generic names (case15_v01.pdb appears in a dozen runs), so an
    unbounded upward search will happily attach another run's structures to this
    one's variants.
    """
    try:
        parts = csv_path.relative_to(root).parts
    except ValueError:
        return csv_path.parent
    # CSV sitting directly in root means root itself is the run.
    return root if len(parts) <= 1 else root / parts[0]


def _candidate_structure_dirs(csv_path: Path, boundary: Path) -> list[Path]:
    """Directories inside `boundary` that could hold this table's structures.

    Structures sit beside the CSV, under it, or in a sibling directory within the
    same run - nesting depth is not consistent across runs, so search the whole
    run subtree. The choice among candidates is made by match count, not position.
    """
    seen, out = set(), []
    for directory in [csv_path.parent, boundary, *sorted(boundary.rglob("*"))]:
        if directory in seen or not directory.is_dir():
            continue
        seen.add(directory)
        out.append(directory)
    return out


def _attach_structures(run: Run, boundary: Path) -> None:
    """Pick the structure directory matching the most variants, and link paths."""
    wanted = {_normalize(v.name) for v in run.variants}
    if not wanted:
        return

    best_dir, best_index, best_hits = None, {}, 0
    n_pdbs_seen = 0
    for directory in _candidate_structure_dirs(run.results_csv, boundary):
        try:
            index = _pdb_index(directory)
        except OSError:
            continue
        n_pdbs_seen += len(index)
        hits = len(wanted & set(index))
        if hits > best_hits:
            best_dir, best_index, best_hits = directory, index, hits

    if best_dir is None:
        # Distinguish "this run never produced structures" (common and fine) from
        # "structures exist but no name matched" (a real matching failure worth
        # looking at, since it means _normalize needs another case).
        if n_pdbs_seen == 0:
            run.warnings.append("no structures in this run - sequence panels only")
        else:
            run.warnings.append(
                f"MATCH FAILURE: {n_pdbs_seen} PDBs nearby, none matched a variant name"
            )
        return

    run.structure_dir = best_dir
    for variant in run.variants:
        variant.pdb_path = best_index.get(_normalize(variant.name))

    missing = len(run.variants) - best_hits
    if missing:
        run.warnings.append(
            f"{missing}/{len(run.variants)} variants have no PDB in {best_dir.name}"
        )


def _attach_siblings(run: Run) -> None:
    """Find the summary table and optimization log sitting next to the results."""
    base = run.results_csv.parent
    summaries = sorted(base.glob("summary*.csv"))
    if summaries:
        # Prefer a summary whose stem shares the results suffix (results_case_15
        # -> summary_table_case_15) so altfix/lichen variants don't cross-pair.
        stem_key = _normalize(run.results_csv.stem.replace("results", ""))
        run.summary_csv = next(
            (s for s in summaries if stem_key and stem_key in _normalize(s.stem)),
            summaries[0],
        )
    logs = sorted(base.glob("*log*.txt"))
    if logs:
        run.log_path = logs[0]


def parse_run(csv_path: Path, root: Path | None = None) -> Run | None:
    """Build a Run from one results CSV, or None if it is not a variant table."""
    csv_path = Path(csv_path)
    table = _read_variant_table(csv_path)
    if table is None:
        return None

    run = Run(results_csv=csv_path, root=root or csv_path.parent)

    for _, row in table.iterrows():
        name = row.get(NAME_COL)
        if pd.isna(name):
            continue
        vh = row.get("VH") if "VH" in table.columns else None
        vl = row.get("VL") if "VL" in table.columns else None
        metrics = {
            col: row[col]
            for col in table.columns
            if col not in (NAME_COL, "VH", "VL") and pd.notna(row[col])
        }
        run.variants.append(
            Variant(
                name=str(name),
                vh=str(vh) if pd.notna(vh) else None,
                vl=str(vl) if pd.notna(vl) else None,
                metrics=metrics,
            )
        )

    if not run.variants:
        return None
    if run.parental is None:
        run.warnings.append("no parental row found - diffs will need an explicit ref")

    _attach_structures(run, _run_boundary(csv_path, run.root))
    _attach_siblings(run)
    return run


def discover(root: Path | str, max_depth: int = 4) -> list[Run]:
    """Find every variant table under root and parse it.

    Returns runs sorted by directory then filename. Unreadable or non-variant
    CSVs are silently skipped - that is the common case, not an error.
    """
    root = Path(root)
    if not root.exists():
        raise FileNotFoundError(f"no such directory: {root}")

    runs = []
    for csv_path in sorted(root.rglob("*.csv")):
        depth = len(csv_path.relative_to(root).parts)
        if depth > max_depth:
            continue
        run = parse_run(csv_path, root=root)
        if run is not None:
            runs.append(run)
    return runs


def _smoke_test(root: str) -> int:
    """Print what discovery finds, so the logic can be checked before rendering."""
    runs = discover(root)
    if not runs:
        print(f"no variant tables found under {root}")
        return 1

    print(f"{len(runs)} variant table(s) under {root}\n")
    total_warn = 0
    for run in runs:
        struct = run.structure_dir.name if run.structure_dir else "-"
        print(f"  {run.label}")
        print(
            f"    variants={len(run.variants):<4} "
            f"structures={run.n_with_structure}/{len(run.variants):<4} "
            f"dir={struct}"
        )
        parental = run.parental
        print(
            f"    parental={parental.name if parental else 'MISSING'}  "
            f"summary={run.summary_csv.name if run.summary_csv else '-'}  "
            f"log={run.log_path.name if run.log_path else '-'}"
        )
        for warning in run.warnings:
            total_warn += 1
            print(f"    ! {warning}")
        print()

    with_struct = sum(1 for r in runs if r.structure_dir)
    print(
        f"summary: {len(runs)} runs, {with_struct} with structures, "
        f"{total_warn} warnings"
    )
    return 0


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "outputs"
    raise SystemExit(_smoke_test(target))
