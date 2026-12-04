"""Read TAP's per-residue patch annotation.

TAP writes `Final_Models/<name>_ABodyBuilder2_Model_Annotated.pdb` on every
successful run. It is an ordinary PDB with three things added, and it is the
only per-residue output TAP produces -- the results JSON holds the patch
*scores* but not the residues they came from:

    occupancy (cols 55-60)  charge, for CDR-vicinity residues only:
                            +1.00 LYS/ARG, +0.10 HIS, -1.00 ASP/GLU, else 0
    B-factor  (cols 61-66)  hydrophobicity on the chosen scale
    HETATM                  marks an IMGT CDR position

Residues outside the CDR vicinity carry 0 in both columns, which means "not
scored" rather than "no hydrophobicity", so they are reported as
annotated=False instead of as zeroes. Confusing the two would draw a
framework residue as the least hydrophobic thing on the surface.

This module is deliberately free of heavy imports: both the tool backends and
the report renderer read this format, and the renderer must stay usable
without the whole scientific stack installed.
"""

from __future__ import annotations

from pathlib import Path

#: TAP names its model files after the antibody.
ANNOTATED_SUFFIX = "_ABodyBuilder2_Model_Annotated.pdb"
MODEL_SUFFIX = "_ABodyBuilder2_Model.pdb"


def parse_annotated_pdb(path) -> dict:
    """Per-residue charge, hydrophobicity and CDR membership from one model."""
    residues, order = {}, []
    with open(path) as handle:
        for line in handle:
            tag = line[:6]
            if tag[:4] != "ATOM" and tag != "HETATM":
                continue
            key = (line[21], line[22:27].strip())
            if key not in residues:
                order.append(key)
                residues[key] = {"chain": key[0], "position": key[1],
                                 "residue": line[17:20].strip(),
                                 "cdr": tag == "HETATM",
                                 "charge": 0.0, "hydrophobicity": 0.0}
            entry = residues[key]
            try:
                entry["charge"] = float(line[54:60].strip() or 0)
                entry["hydrophobicity"] = max(entry["hydrophobicity"],
                                              float(line[60:66].strip() or 0))
            except ValueError:
                pass
    rows = []
    for key in order:
        row = residues[key]
        row["annotated"] = bool(row["hydrophobicity"] or row["charge"])
        rows.append(row)
    scored = [r for r in rows if r["annotated"]]
    return {
        "residues": rows,
        "cdr_vicinity_residues": len(scored),
        "hydrophobic_top": sorted(
            (r for r in scored if r["hydrophobicity"]),
            key=lambda r: -r["hydrophobicity"])[:10],
        "positive": [r for r in scored if r["charge"] > 0],
        "negative": [r for r in scored if r["charge"] < 0],
    }


def models_in(output_path) -> dict:
    """Map each antibody name in a TAP output directory to what it left."""
    models = {}
    final = Path(output_path) / "Final_Models"
    if not final.is_dir():
        return models
    for annotated in sorted(final.glob("*" + ANNOTATED_SUFFIX)):
        name = annotated.name[: -len(ANNOTATED_SUFFIX)]
        plain = final / (name + MODEL_SUFFIX)
        entry = {"annotated_model": str(annotated.absolute())}
        if plain.exists():
            entry["model"] = str(plain.absolute())
        try:
            entry["patches"] = parse_annotated_pdb(annotated)
        except OSError as exc:
            entry["patches_error"] = str(exc)
        models[name] = entry
    return models
