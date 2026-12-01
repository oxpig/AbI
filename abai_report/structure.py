"""Superposition of candidate structures onto the parental.

ABodyBuilder2 folds every sequence independently, so two predicted Fvs come out
in unrelated coordinate frames. Overlaying them raw shows nothing but that fact.
Each candidate is therefore rigid-body fitted onto the parental before it reaches
the page.

The fit uses **framework CA atoms only**. Including the CDRs would let a genuinely
different loop conformation - often the thing you are trying to see - drag the
whole alignment and smear the difference across the entire domain. Fitting on the
conserved framework keeps the frame stable so loop differences stay visible where
they actually are.

Reported RMSD is over those framework atoms, i.e. how well the scaffolds agree,
not how similar the loops are.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from Bio.PDB import PDBIO, PDBParser, Superimposer

# Same IMGT CDR definition as structural_pipeline.py's CDRset.
CDR_POSITIONS = set(range(27, 39)) | set(range(56, 66)) | set(range(105, 118))

# Below this many shared framework CAs a fit is not trustworthy - report it
# rather than returning a confident-looking transform built from nothing.
MIN_FIT_ATOMS = 30


@dataclass
class Superposition:
    """Result of fitting one candidate onto the parental."""

    pdb_text: str          # candidate coordinates, moved into the parental frame
    rmsd: float | None     # framework CA RMSD in Angstrom
    n_atoms: int           # how many CA pairs the fit used
    note: str | None = None


def _parse(path: Path):
    return PDBParser(QUIET=True).get_structure(path.stem, str(path))[0]


def _framework_ca(model) -> dict:
    """{(chain, resseq, icode): CA atom} for framework positions only."""
    out = {}
    for chain in model:
        for residue in chain:
            het, resseq, icode = residue.id
            if het.strip():                      # skip waters / heteroatoms
                continue
            if resseq in CDR_POSITIONS:          # framework only
                continue
            if "CA" not in residue:
                continue
            out[(chain.id, resseq, icode.strip())] = residue["CA"]
    return out


def _to_text(model) -> str:
    """Serialize a model back to PDB text, ATOM records only."""
    io_ = PDBIO()
    io_.set_structure(model)
    buf = io.StringIO()
    io_.save(buf)
    return "\n".join(
        ln for ln in buf.getvalue().splitlines()
        if ln.startswith(("ATOM", "TER", "END"))
    )


def superpose(candidate_pdb, parental_pdb) -> Superposition | None:
    """Fit `candidate_pdb` onto `parental_pdb`; return moved coordinates.

    Returns None when either file cannot be read. When the two share too few
    framework positions the candidate is returned untransformed, with a note -
    an unaligned overlay is obvious on screen, a silently bad fit is not.
    """
    candidate_pdb, parental_pdb = Path(candidate_pdb), Path(parental_pdb)
    try:
        moving = _parse(candidate_pdb)
        fixed = _parse(parental_pdb)
    except Exception:
        return None

    fixed_ca, moving_ca = _framework_ca(fixed), _framework_ca(moving)
    shared = sorted(set(fixed_ca) & set(moving_ca))

    if len(shared) < MIN_FIT_ATOMS:
        return Superposition(
            pdb_text=_to_text(moving),
            rmsd=None,
            n_atoms=len(shared),
            note=f"only {len(shared)} shared framework CA - not superposed",
        )

    sup = Superimposer()
    sup.set_atoms([fixed_ca[k] for k in shared], [moving_ca[k] for k in shared])
    # Apply to every atom of the candidate, not just the ones used for fitting.
    sup.apply(list(moving.get_atoms()))

    return Superposition(
        pdb_text=_to_text(moving),
        rmsd=round(float(sup.rms), 2),
        n_atoms=len(shared),
    )


def read_pdb_text(path) -> str | None:
    """Coordinate records only, for embedding a structure that needs no fitting."""
    try:
        lines = Path(path).read_text(errors="ignore").splitlines()
    except OSError:
        return None
    keep = [ln for ln in lines if ln.startswith(("ATOM", "TER", "END"))]
    return "\n".join(keep) if keep else None


# Three-letter to one-letter, for reading sequence off a structure.
_AA3 = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C", "GLN": "Q",
    "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I", "LEU": "L", "LYS": "K",
    "MET": "M", "PHE": "F", "PRO": "P", "SER": "S", "THR": "T", "TRP": "W",
    "TYR": "Y", "VAL": "V", "MSE": "M", "SEC": "U", "PYL": "O",
}


def imgt_sequence(pdb) -> dict:
    """Read the IMGT-numbered sequence off a structure.

    Returns {(chain, resseq, icode): one_letter}. ABodyBuilder2 writes IMGT
    numbering into the PDB, so this recovers the exact numbering without ANARCI -
    which is what lets the alignment panel work on Windows. Positions IMGT deletes
    (short loops) are simply absent, which is what makes them align as gaps.
    """
    try:
        model = _parse(Path(pdb))
    except Exception:
        return {}

    out = {}
    for chain in model:
        for residue in chain:
            het, resseq, icode = residue.id
            if het.strip():
                continue
            aa = _AA3.get(residue.get_resname().strip().upper())
            if aa:
                out[(chain.id, resseq, icode.strip())] = aa
    return out
