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

import re
from pathlib import Path

from abi_report import (patches, roles as roles_module, run as run_module,
                        structure as structure_module)

HERE = Path(__file__).resolve().parent.parent
OUTPUTS = HERE / "outputs"

#: Humatch's pass mark, the same figure the HTML report tints against.
HUMANNESS_GOOD = 0.9

#: TAP's five flags, in TAP's own order. The results table spells them
#: `TAP_PSH`; TAP's own output spells them `PSH`.
TAP_KEYS = ("L", "PSH", "PPC", "PNC", "SFvCSP")

#: How many structures to send, and how many bytes of PDB text to spend on
#: them. Everything the panel shows travels in the tool result, because this
#: host refuses a `tools/call` from a panel and renders only the page the
#: tool declares (`abi_panel/HOST_FINDINGS.md`): there is no second chance to
#: fetch a structure once the panel is open, and no way to put one in the
#: page itself. A structure costs about 100 kB of that one message, so the
#: cap is low and deliberate. Past it an antibody keeps its flags, its
#: residues and its sequence and loses only the 3D view, and says so.
MAX_STRUCTURES = 2
MAX_STRUCTURE_BYTES = 400_000
#: The same limits for a page built around one run. That page reaches the
#: panel as the resource the tool declares, not through the result, so it
#: costs the conversation nothing and can carry every structure.
EMBED_MAX_STRUCTURES = 24
EMBED_STRUCTURE_BYTES = 6_000_000


class NotAllowed(ValueError):
    """A path the panel will not read."""


def _spellings(raw: Path):
    """Every reasonable way of writing one run directory.

    A run gets named three ways in practice: `outputs/claude_code/run`, as a
    path from the repository root; `claude_code/run`, as a path from the
    outputs folder; and the run's own directory name. All three mean the same
    directory, and which one a caller reaches for is not something to make
    them guess -- the first attempt at this resolved a relative path against
    the process's working directory, which is not the repository root when
    the host starts the server, so the commonest spelling of all turned into
    `outputs/outputs/claude_code/run` and was refused.
    """
    yield HERE / raw                        # from the repository root
    yield OUTPUTS / raw                     # from the outputs folder
    parts = raw.parts
    if parts and parts[0] == OUTPUTS.name:
        yield OUTPUTS / Path(*parts[1:])    # outputs/ written twice over
    yield Path.cwd() / raw                  # whatever the caller is in


def resolve_run_dir(raw: str) -> Path:
    """The run directory, or a refusal.

    The panel reads whatever it is pointed at and serves it to a page, so the
    path is checked rather than trusted: it must be a directory, and it must
    resolve to somewhere inside AbI's outputs folder. `resolve()` is what
    makes `../` and a symlink out of the tree fail here instead of succeeding
    quietly -- and it runs on the path that was chosen, so a spelling that
    resolves outside the tree is refused however it was written.
    """
    if not str(raw).strip():
        raise NotAllowed("no run directory given")
    given = Path(str(raw).strip()).expanduser()

    if given.is_absolute():
        path = given.resolve()
    else:
        tried = []
        path = None
        for spelling in _spellings(given):
            tried.append(spelling)
            if spelling.is_dir():
                path = spelling.resolve()
                break
        if path is None:
            raise NotAllowed(
                f"no such run directory: {raw}. Looked for it as "
                + ", ".join(str(t) for t in tried) + ".")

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


def tap_runs(run_dir: Path) -> list[Path]:
    """TAP output directories under a run, found by schema and not by name.

    A TAP run is a directory holding a results JSON and the annotated models
    TAP writes beside it. Keying off the `tap_output_*` naming would miss the
    older runs, which is the same reason `abi_report.run` tests schemas.
    """
    found = {path.parent for path in run_dir.rglob("TAP_Results_*.json")}
    return sorted(d for d in found if (d / "Final_Models").is_dir())


def _tap_dir_for(run_dir: Path, names) -> Path | None:
    """Whichever TAP run covers the most of these candidates."""
    wanted = {run_module._normalize(name) for name in names}
    best, best_score = None, ()
    for directory in tap_runs(run_dir):
        try:
            models = patches.abi_tap_annotation.models_in(directory)
        except Exception:                   # noqa: BLE001 - a bad dir is skipped
            continue
        if not models:
            continue
        covered = len(wanted & {run_module._normalize(m) for m in models})
        score = (covered, len(models), directory.name)
        if score > best_score:
            best, best_score = directory, score
    return best


def _trim_structures(payload: dict,
                     budget: int = MAX_STRUCTURE_BYTES) -> None:
    """Drop the 3D view of anything past the page's byte budget."""
    spent = 0
    for antibody in payload["antibodies"]:
        pdb = antibody["payload"].get("pdb")
        if not pdb:
            # Already past `max_structures` when the payload was built.
            antibody["payload"] = {"pdb": None, "residues": [], "cdr": [],
                                   "seq": []}
            continue
        if spent + len(pdb) > budget:
            # The residue ledger and the sequence strip go with it. They are
            # 10 kB an antibody, which is nothing in a file and a great deal
            # in a message that has to carry every candidate; an antibody
            # that is not being drawn keeps its flags, which is what the
            # developability question is actually asked of.
            antibody["payload"] = {"pdb": None, "residues": [], "cdr": [],
                                   "seq": []}
            payload["dropped"].append(antibody["name"])
        else:
            spent += len(pdb)
    payload["structure_bytes"] = spent


#: What a run calls the antibody it started from. `abi_report.run` already
#: treats these as the parental when it reads a results table; TAP's output
#: directory is written by a different step and picks its own, so the row
#: called `Original` and the model called `parental` are the same antibody
#: under two names and have to be matched as one.
PARENTAL_NAMES = {"parental", "parent", "wt", "original"}


def _match(name: str, is_parental: bool, by_name: dict):
    """One candidate's entry in a TAP run, by name or by both being parental."""
    found = by_name.get(run_module._normalize(name))
    if found is not None or not is_parental:
        return found
    for key, entry in by_name.items():
        if key in PARENTAL_NAMES:
            return entry
    return None


def developability(rows: list, tap: dict | None) -> list:
    """The five TAP flags per candidate, with the value behind each one.

    Two things are being merged. TAP's own output directory has the numbers
    and the flags; a results table has only the flag word. So a candidate
    TAP was run on shows `110.58 amber`, one that only reached the table
    shows the word alone, and one that was never measured says so. The
    thresholds are TAP's, read once in `build`.
    """
    by_name = {}
    if tap:
        for antibody in tap["antibodies"]:
            by_name[run_module._normalize(antibody["name"])] = antibody
    out = []
    for row in rows:
        antibody = _match(row["name"], row["is_parental"], by_name)
        measured = {m["key"]: m for m in (antibody["metrics"] if antibody else [])}
        flags = []
        for key in TAP_KEYS:
            metric = measured.get(key)
            # The table's own flag, for a candidate TAP's output no longer
            # covers -- a run can hold ten candidates and four TAP directories.
            table_flag = row["tap"].get(f"TAP_{key}", {"state": "not run"})
            if metric is not None:
                flags.append({
                    "key": key, "name": patches.METRIC_NAMES[key],
                    "value": {"value": metric["value"], "state": "ok"},
                    "flag": {"value": metric.get("flag", "grey"), "state": "ok"},
                    "source": "tap",
                })
            else:
                flags.append({
                    "key": key, "name": patches.METRIC_NAMES[key],
                    "value": {"value": None, "state": "not run"},
                    "flag": (table_flag if table_flag.get("state") == "ok"
                             else {"value": None, "state": "not run"}),
                    "source": "table" if table_flag.get("state") == "ok" else None,
                })
        out.append({"name": row["name"], "is_parental": row["is_parental"],
                    "flags": flags,
                    "has_tap_run": antibody is not None})
    return out


def _from_pdbs(variants: list, max_structures: int) -> list:
    """Structures for a run that never ran TAP, read from its PDBs.

    `abi_report.run` has already matched each candidate to its PDB, so the
    3D view does not depend on TAP having run -- a folded pair is enough.
    There are no patch scores without TAP, so `residues` is empty and the
    patch colouring says so; the sequence, the CDRs and the colourings that
    come from the run itself (substitutions, paratope, flexibility) all work.
    """
    out = []
    for variant in variants:
        path = variant.pdb_path
        if not path or len(out) >= max_structures:
            continue
        text = structure_module.read_pdb_text(path)
        if not text:
            continue
        seq = []
        for (chain, pos, icode), aa in structure_module.imgt_sequence(path).items():
            imgt = f"{pos}{icode}".strip()
            seq.append({"c": chain, "i": imgt, "a": aa,
                        "cdr": _region(imgt).startswith("CDR"), "s": False})
        seq.sort(key=lambda r: (r["c"], int(re.sub(r"\D", "", r["i"]) or 0), r["i"]))
        out.append({
            "name": variant.name,
            "chains": sorted({r["c"] for r in seq}),
            "counts": {"residues": len(seq), "scored": 0, "positive": 0,
                       "negative": 0,
                       "cdr": sum(1 for r in seq if r["cdr"])},
            "tap": False,
            "in_table": True,
            "payload": {"pdb": text, "residues": [],
                        "cdr": [{"c": r["c"], "i": r["i"]} for r in seq if r["cdr"]],
                        "seq": seq},
        })
    return out


def structures(rows: list, tap: dict | None,
               max_structures: int = MAX_STRUCTURES,
               variants: list | None = None) -> list:
    """Each antibody TAP modelled: the structure, the residues, the sequence.

    The contents come straight from `abi_report.patches`, which is what the
    patch-map report renders, so the panel's 3D view and the report's are the
    same structure annotated the same way.
    """
    if not tap:
        return _from_pdbs(variants or [], max_structures)
    in_table = {run_module._normalize(row["name"]) for row in rows}
    if any(row["is_parental"] for row in rows):
        in_table |= PARENTAL_NAMES
    out = []
    for antibody in tap["antibodies"]:
        out.append({
            "name": antibody["name"],
            "chains": antibody["chains"],
            "counts": antibody["counts"],
            "in_table": run_module._normalize(antibody["name"]) in in_table,
            "payload": antibody["payload"],
        })
    return out


def _structures_only(run_dir) -> list:
    """A run that folded an antibody and wrote no table at all.

    A single `predict_structure` call leaves a PDB and some JSON, no results
    CSV. The user's rule is that anything in 3D is shown in the panel, so a
    folder like that is still a run: one candidate per PDB, named after the
    file, with the sequences read back out of the model. There are no
    metrics, and the page says so wherever a metric would go.
    """
    paths = sorted(p for p in Path(run_dir).rglob("*.pdb")
                   if p.is_file())[:MAX_STRUCTURES * 4]
    if not paths:
        return []
    variants = []
    for path in paths:
        chains: dict[str, list[str]] = {}
        for (chain, _pos, _icode), aa in (
                structure_module.imgt_sequence(path) or {}).items():
            chains.setdefault(chain, []).append(aa)
        if not chains:
            continue
        variants.append(run_module.Variant(
            name=path.stem,
            vh="".join(chains.get("H", [])) or None,
            vl="".join(chains.get("L", [])) or None,
            metrics={},
            pdb_path=path))
    if not variants:
        return []
    return [run_module.Run(
        results_csv=Path(run_dir) / "structures.pdb",
        root=Path(run_dir),
        variants=variants,
        structure_dir=paths[0].parent,
        warnings=["This run wrote no results table, so the panel is showing "
                  "the structures it folded and nothing else."])]


def build(run_dir, table: str | None = None,
          max_structures: int = MAX_STRUCTURES,
          structure_bytes: int = MAX_STRUCTURE_BYTES) -> dict:
    """Everything the panel needs from one run directory.

    A run can hold several results tables; the one with the most structures
    wins, as it does for the HTML report, and the others are named so the
    page can say that a choice was made.
    """
    run_dir = resolve_run_dir(run_dir)
    found = run_module.discover(run_dir)
    if not found:
        found = _structures_only(run_dir)
    if not found:
        raise NotAllowed(
            f"nothing to show under {run_dir}. The panel needs either a "
            "results table -- a CSV with a `name` column and VH or VL -- or "
            "at least one PDB; this directory has neither.")
    if table:
        chosen = next((r for r in found if table in r.label), found[0])
    else:
        # Measurements first, structures second. A selection run writes
        # several tables over the same candidates and only one of them
        # carries the humanness and TAP columns; picking by structure count
        # alone lands on a table where every cell reads "not run".
        chosen = max(found, key=_informativeness)

    rows = candidates(chosen)
    warnings = list(chosen.warnings)

    # The developability and structure tabs both come out of TAP's own output
    # directory, through the same `abi_report.patches` the patch-map report
    # uses. A run without one keeps the Compare tab and says "not run" in the
    # other two, which is the honest reading.
    tap = None
    tap_dir = _tap_dir_for(run_dir, [row["name"] for row in rows])
    if tap_dir is not None:
        try:
            tap = patches.build_payload(tap_dir, max_structures=max_structures)
            for antibody in tap["antibodies"]:
                antibody["seq_full"] = list(antibody["payload"].get("seq") or [])
            _trim_structures(tap, structure_bytes)
        except Exception as error:          # noqa: BLE001 - one bad TAP run
            tap = None
            warnings.append(f"TAP output at {tap_dir.name} could not be read: "
                            f"{error}")
    dev = developability(rows, tap)
    structs = structures(rows, tap, max_structures, chosen.variants)
    role_map = roles(run_dir, chosen)
    if tap is None:
        # The structures still draw, read from the run's own PDBs; only the
        # flags and the patch colouring need TAP.
        warnings.append(
            "No TAP output directory under this run, so there are no "
            "developability flags and no patch colouring. "
            + ("The structures are the run's own models."
               if structs else "Run TAP on these candidates to fill them."))
    para, flex = paratope(run_dir), flexibility(run_dir)
    for struct in structs:
        payload = struct["payload"]
        payload["paratope"] = para.get(struct["name"], {}) if payload.get("pdb") else {}
        payload["flex"] = flex.get(struct["name"], []) if payload.get("pdb") else []
    # The sequence strip goes with a dropped structure; the substitutions
    # need it, so read it off the TAP payload before trimming.
    seqs = {ab["name"]: ab.get("seq_full") for ab in (tap or {}).get("antibodies", [])}
    muts = mutations([{**s, "seq_full": seqs.get(s["name"])} for s in structs],
                     para, flex)
    return {
        "run": str(run_dir),
        "table": chosen.label,
        "other_tables": [r.label for r in found if r is not chosen],
        "thresholds": patches.thresholds(),
        "metric_names": patches.METRIC_NAMES,
        "tap_keys": list(TAP_KEYS),
        "tap_run": str(tap_dir) if tap_dir else None,
        "candidates": rows,
        "developability": dev,
        "structures": structs,
        # Not the same thing as a candidate having no structure: these are
        # the ones whose structure exists and was not sent, because the panel
        # gets one message and a structure is 100 kB of it. A candidate with
        # no structure at all shows as `has_structure: false`.
        "structures_not_sent": list(tap["dropped"]) if tap else [],
        "counts": {
            "candidates": len(rows),
            "with_structure": sum(1 for r in rows if r["has_structure"]),
            "humanness_at_pass": sum(
                1 for r in rows
                if (r["humanness"]["CNN_P"]["value"] or 0) >= HUMANNESS_GOOD),
            "with_tap": sum(1 for row in dev if row["has_tap_run"]),
            "structures_inlined": sum(
                1 for s in structs if s["payload"].get("pdb")),
        },
        "warnings": warnings,
        "mutations": muts,
        "roles": role_map,
        "files": run_files(run_dir),
    }


# --- the rest of a run: its files, its substitutions, paratope and loops ----

#: What the Files tab will carry of one CSV. The page has no size budget (it
#: never enters the conversation) but a panel is not a spreadsheet: past
#: these the tab says how much it left out, and names the file to open.
FILE_MAX_ROWS = 2000
FILE_MAX_BYTES = 2_000_000

#: IMGT's regions. The CDR ranges are the ones `abi_report` marks as CDR.
IMGT_REGIONS = (("FR1", 1, 26), ("CDR1", 27, 38), ("FR2", 39, 55),
                ("CDR2", 56, 65), ("FR3", 66, 104), ("CDR3", 105, 117),
                ("FR4", 118, 129))

#: A Paragraph score at or above this counts as paratope. Paragraph's own
#: authors draw the line at 0.734 for their F1-optimal call; the panel shows
#: the score beside the word, so the cut-off is visible rather than buried.
PARATOPE_CALL = 0.734


def _region(position: str) -> str:
    digits = "".join(ch for ch in str(position) if ch.isdigit())
    if not digits:
        return "?"
    number = int(digits)
    for name, low, high in IMGT_REGIONS:
        if low <= number <= high:
            return name
    return "?"


def run_files(run_dir: Path) -> list:
    """Every CSV the run wrote, at its top level and one folder down.

    Read as text, cell for cell: the Files tab shows what is in the file,
    not what a parser decided it meant. Numbers are recognised on the page,
    for sorting, and nowhere else.
    """
    import csv
    out = []
    paths = sorted(run_dir.glob("*.csv")) + sorted(run_dir.glob("*/*.csv"))
    for path in paths:
        entry = {"name": path.name, "path": str(path.relative_to(run_dir)),
                 "bytes": path.stat().st_size, "columns": [], "rows": [],
                 "n_rows": 0, "note": None}
        if entry["bytes"] > FILE_MAX_BYTES:
            entry["note"] = (f"{entry['bytes'] // 1024} kB, too large for the "
                             "panel: open the file itself.")
            out.append(entry)
            continue
        try:
            with path.open(newline="", encoding="utf-8", errors="replace") as handle:
                reader = csv.reader(handle)
                header = next(reader, [])
                rows = []
                for row in reader:
                    entry["n_rows"] += 1
                    if len(rows) < FILE_MAX_ROWS:
                        rows.append(row)
        except (OSError, csv.Error) as error:
            entry["note"] = f"could not be read: {error}"
            out.append(entry)
            continue
        # pandas writes its index as an unnamed first column.
        if header and header[0] == "":
            header = ["#"] + header[1:]
        entry["columns"], entry["rows"] = header, rows
        if entry["n_rows"] > FILE_MAX_ROWS:
            entry["note"] = (f"showing the first {FILE_MAX_ROWS} of "
                             f"{entry['n_rows']} rows.")
        out.append(entry)
    return out


def _tool_dirs(run_dir: Path, prefix: str) -> list[Path]:
    return sorted(p for p in run_dir.glob(prefix + "*") if p.is_dir())


def paratope(run_dir: Path) -> dict:
    """Paragraph's score per residue, by antibody: {name: {"H:27": 0.11}}."""
    import csv
    out = {}
    for folder in _tool_dirs(run_dir, "paragraph_output"):
        path = folder / "paratope_predictions.csv"
        if not path.is_file():
            continue
        with path.open(newline="") as handle:
            for row in csv.DictReader(handle):
                try:
                    score = float(row["pred"])
                except (KeyError, ValueError):
                    continue
                name = row.get("pdb") or folder.name
                chain = row.get("chain_type") or row.get("chain_id")
                out.setdefault(name, {})[f"{chain}:{row.get('IMGT')}"] = round(score, 3)
    return out


def flexibility(run_dir: Path) -> dict:
    """ITsFlexible's score per loop, by antibody: {name: [{c, start, end, p}]}."""
    import csv
    out = {}
    for folder in _tool_dirs(run_dir, "itsflexible_output"):
        path = folder / "predictions.csv"
        if not path.is_file():
            continue
        with path.open(newline="") as handle:
            for row in csv.DictReader(handle):
                try:
                    loop = {"c": row["chain"], "start": int(row["resi_start"]),
                            "end": int(row["resi_end"]),
                            "p": round(float(row["preds"]), 3)}
                except (KeyError, ValueError):
                    continue
                out.setdefault(Path(row.get("pdb", "")).stem, []).append(loop)
    return out


def _loop_of(loops: list, chain: str, position: str):
    digits = "".join(ch for ch in str(position) if ch.isdigit())
    if not digits:
        return None
    number = int(digits)
    return next((l for l in loops
                 if l["c"] == chain and l["start"] <= number <= l["end"]), None)


def roles(run_dir, chosen) -> dict:
    """The structural role of each substitution, from the run's roles.json.

    Read with `abi_report.roles`, the same reader the HTML report uses, and
    carrying the same four categories and the same colours -- the panel and
    the report show one run, and must not disagree about which substitution
    is red. A run that never went through `ab-diversity-select` has no
    roles.json, and the colouring says it was not run.
    """
    found = roles_module.find_roles_files(chosen)
    if not found:
        return {}
    try:
        profiles = roles_module.load_roles(found[0])
    except Exception:                      # noqa: BLE001 - colouring only
        return {}
    out = {}
    for name, profile in profiles.items():
        out[name] = {
            f"{sub.chain}:{sub.imgt}{sub.insertion}": {
                "role": sub.role, "risky": sub.risky,
                "category": sub.category, "color": sub.color,
                "from": sub.ref, "to": sub.new,
            }
            for sub in profile.substitutions
        }
    return out


def mutations(structs: list, para: dict, flex: dict) -> dict:
    """Each candidate's substitutions against the parental, on IMGT numbering.

    Read off the structures' own IMGT-numbered sequences, which is what the
    3D view draws, so a row clicked here lands on the same residue there.
    A candidate without a structure has no numbering to compare on, and is
    named as such rather than counted as unchanged.
    """
    parental = next((s for s in structs
                     if s["name"].lower() in PARENTAL_NAMES), None)
    if parental is None or not parental.get("seq_full"):
        return {"rows": [], "parental": None,
                "note": "No parental structure, so no IMGT numbering to "
                        "compare the candidates on."}
    ref = {f"{r['c']}:{r['i']}": r["a"] for r in parental["seq_full"]}
    rows, missing = [], []
    for s in structs:
        if s is parental:
            continue
        seq = s.get("seq_full") or []
        if not seq:
            missing.append(s["name"])
            continue
        mine = {f"{r['c']}:{r['i']}": r["a"] for r in seq}
        for key in sorted(set(ref) | set(mine), key=_position_key):
            old, new = ref.get(key, "-"), mine.get(key, "-")
            if old == new:
                continue
            chain, position = key.split(":", 1)
            score = para.get(s["name"], {}).get(key)
            loop = _loop_of(flex.get(s["name"], []), chain, position)
            rows.append({
                "cand": s["name"], "chain": chain, "imgt": position,
                "from": old, "to": new, "region": _region(position),
                "paratope": score,
                "in_paratope": None if score is None else score >= PARATOPE_CALL,
                "loop_flex": loop["p"] if loop else None,
            })
    return {"rows": rows, "parental": parental["name"],
            "no_structure": missing, "paratope_call": PARATOPE_CALL,
            "with_paratope": sorted(para), "with_flex": sorted(flex)}


def _position_key(key: str):
    chain, position = key.split(":", 1)
    digits = "".join(ch for ch in position if ch.isdigit()) or "0"
    return (chain != "H", int(digits), position)


# --- what one panel shows --------------------------------------------------

#: The panel's views, in the order their tabs appear.
VIEWS = ("compare", "developability", "structure", "mutations", "files",
         "liabilities")
#: Other words for them, as a request is likely to put it. A colouring word
#: also picks the structure's colouring.
VIEW_ALIASES = {
    "humanness": ("compare", None), "humatch": ("compare", None),
    "table": ("compare", None), "candidates": ("compare", None),
    "tap": ("developability", None), "flags": ("developability", None),
    "patches": ("structure", "patches"), "patch_map": ("structure", "patches"),
    "3d": ("structure", None), "structures": ("structure", None),
    "paratope": ("structure", "paratope"), "flexibility": ("structure", "flex"),
    "substitutions": ("mutations", None), "csv": ("files", None),
    "liability": ("liabilities", None),
}
COLOURINGS = ("patches", "paratope", "flex", "muts", "risk")


class BadView(ValueError):
    """A view, candidate or focus that the run cannot show."""


def _views(raw) -> tuple[list, str | None]:
    if not raw:
        return list(VIEWS), None
    if isinstance(raw, str):
        raw = [part.strip() for part in raw.split(",")]
    views, colour = [], None
    for word in raw:
        key = str(word).strip().lower().replace(" ", "_").replace("-", "_")
        view, implied = (key, None) if key in VIEWS else VIEW_ALIASES.get(key, (None, None))
        if view is None:
            raise BadView(f"no view called {word!r}. Views: {', '.join(VIEWS)}; "
                          f"also {', '.join(sorted(VIEW_ALIASES))}.")
        if view not in views:
            views.append(view)
        colour = colour or implied
    return [v for v in VIEWS if v in views], colour


def shape(payload: dict, views=None, candidates=None, focus=None,
          color_by=None, display=None) -> dict:
    """Narrow a run's payload to what one panel is asked to show.

    The panel was one fixed viewer; a question about one score does not
    need the other four tabs, and a question about one candidate does not
    need the other nine. What is left out is not built into the page, so a
    small panel is a small page.
    """
    chosen, implied = _views(views)
    colour = color_by or implied
    if colour == "flexibility":
        colour = "flex"
    if colour in ("mutations", "substitutions"):
        colour = "muts"
    if colour in ("roles", "structural_risk"):
        colour = "risk"
    if colour is not None and colour not in COLOURINGS:
        raise BadView(f"no colouring called {color_by!r}. Colourings: "
                      f"{', '.join(COLOURINGS)}.")

    names = [c["name"] for c in payload["candidates"]]
    by_lower = {n.lower(): n for n in names}
    structure_names = {s["name"].lower(): s["name"] for s in payload["structures"]}
    keep = None
    if candidates:
        if isinstance(candidates, str):
            candidates = [c.strip() for c in candidates.split(",")]
        wanted = [str(c).strip() for c in candidates if str(c).strip()]
        unknown = [c for c in wanted if c.lower() not in by_lower
                   and c.lower() not in structure_names]
        if unknown:
            raise BadView(f"not in this run: {', '.join(unknown)}. Candidates: "
                          f"{', '.join(names)}.")
        keep = {c.lower() for c in wanted}

    focus_name, focus_residue = None, None
    if focus:
        bits = str(focus).split(":")
        focus_name = bits[0].strip()
        if focus_name.lower() not in by_lower and focus_name.lower() not in structure_names:
            raise BadView(f"focus {focus_name!r} is not in this run. Candidates: "
                          f"{', '.join(names)}.")
        if len(bits) == 3:
            focus_residue = {"c": bits[1].strip().upper(), "i": bits[2].strip()}
        if keep is not None:
            keep.add(focus_name.lower())

    def kept(name, is_parental=False):
        # The parental stays: every difference is measured from it.
        return keep is None or is_parental or name.lower() in keep \
            or name.lower() in PARENTAL_NAMES

    out = dict(payload)
    out["candidates"] = [c for c in payload["candidates"]
                         if kept(c["name"], c.get("is_parental"))]
    out["developability"] = [d for d in payload["developability"]
                             if kept(d["name"], d.get("is_parental"))]
    structs = [s for s in payload["structures"] if kept(s["name"])]
    if "structure" not in chosen:
        # No 3D view asked for: the coordinates are most of the page.
        structs = [{**s, "payload": {"pdb": None, "residues": [], "cdr": [],
                                     "seq": [], "paratope": {}, "flex": []}}
                   for s in structs]
    out["structures"] = structs
    out["roles"] = {name: positions
                    for name, positions in (payload.get("roles") or {}).items()
                    if kept(name)}
    muts = dict(payload.get("mutations") or {})
    muts["rows"] = [m for m in muts.get("rows", []) if kept(m["cand"])]
    out["mutations"] = muts
    if "files" not in chosen:
        out["files"] = []
    rows = out["candidates"]
    out["counts"] = {
        **payload["counts"],
        "candidates": len(rows),
        "with_structure": sum(1 for r in rows if r["has_structure"]),
        "humanness_at_pass": sum(
            1 for r in rows
            if (r["humanness"]["CNN_P"]["value"] or 0) >= HUMANNESS_GOOD),
        "with_tap": sum(1 for d in out["developability"] if d["has_tap_run"]),
        "structures_inlined": sum(1 for s in structs if s["payload"].get("pdb")),
    }
    if display not in ("inline", "fullscreen"):
        # A comparison or a structure is something to keep working in; one
        # table answering one question can scroll away with the chat.
        display = ("fullscreen" if "structure" in chosen or len(chosen) >= 3
                   else "inline")
    out["view"] = {"views": chosen, "color_by": colour, "display": display,
                   "focus": ({"name": by_lower.get(focus_name.lower(),
                                                  structure_names.get(focus_name.lower(), focus_name)),
                              "residue": focus_residue} if focus_name else None),
                   "subset": sorted(keep) if keep is not None else None}
    return out


def light(payload: dict) -> dict:
    """The same run with the heavy parts taken out.

    Two routes into a panel, and they cost differently. A text content block
    reaches the page and not the conversation, which is where the structures
    belong -- but it is not delivered by every host. `structuredContent` is
    delivered by this one and lands in the conversation, so what goes there
    has to be worth its context: the table, the flags and the counts, and
    none of the residues, sequences or PDB text.
    """
    thin = dict(payload)
    thin["structures"] = [
        {**s, "payload": {"pdb": None, "residues": [], "cdr": [], "seq": []}}
        for s in payload.get("structures", [])
    ]
    # The counts have to describe this copy, not the one it was cut from. A
    # payload saying two structures were sent while every structure in it is
    # empty is a payload nobody can reason about.
    sent = [s["name"] for s in payload.get("structures", [])
            if s["payload"].get("pdb")]
    thin["counts"] = {**payload.get("counts", {}), "structures_inlined": 0}
    thin["structures_not_sent"] = [s["name"] for s in payload.get("structures", [])]
    thin["structures_held_back"] = sent
    return thin


def flagged(payload: dict) -> list:
    """The candidates with any TAP flag that is not green, in a few words each.

    The model's view of the run: enough to say which candidate to look at
    and why, without the table.
    """
    out = []
    for row in payload.get("developability", []):
        flags = [f"{flag['key']} {flag['flag']['value']} "
                 f"({flag['value']['value']})"
                 for flag in row["flags"]
                 if flag["flag"].get("value") not in (None, "green")]
        if flags:
            out.append({"name": row["name"], "flags": flags})
    return out


def summary(payload: dict) -> str:
    """The short text the model gets, instead of the table."""
    counts = payload["counts"]
    lines = [f"{counts['candidates']} candidates in {payload['table']}, "
             f"{counts['humanness_at_pass']} at or above CNN_P "
             f"{HUMANNESS_GOOD}, {counts['with_structure']} with a structure."]
    lines.append(f"TAP flags for {counts.get('with_tap', 0)} of them, "
                 f"{counts.get('structures_inlined', 0)} structures in the "
                 "panel.")
    reds = [row["name"] for row in payload.get("developability", [])
            if any(flag["flag"].get("value") == "red" for flag in row["flags"])]
    if not reds:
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
