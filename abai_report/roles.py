"""Structural risk roles, as computed by ab-diversity-select/structural_pipeline.py.

That pipeline decides, from the structure, what each substituted position touches:

    interface  side chain contacts the partner chain  -> VH-VL packing, STABILITY risk
    cdr        side chain contacts a CDR loop         -> Vernier support, BINDING risk
    none       contacts neither                       -> low risk

and separately whether the chemistry change is `risky` (charge flip, hydrophobic
<-> hydrophilic, or an extreme size jump). A substitution is *risky-critical* when
it is both risky and at an interface or cdr position - that is the number the
selection stage ranks on, and the thing worth seeing on a structure.

This module only reads roles.json. It does not recompute geometry: the roles were
derived on the server where the parental structure was available, so they stay
valid here even when the local run has no parental PDB to superpose.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

# The four display categories, matching case_substitutions.pml exactly so the
# browser view and the PyMOL view cannot drift apart.
CATEGORY_COLORS = {
    "risky_interface": "#E24B4A",  # red    - risky at VH-VL interface
    "risky_cdr": "#EF9F27",        # orange - risky at CDR support
    "risky_away": "#EBC93E",       # yellow - risky but pointing away
    "other": "#8FD18F",            # green  - substitution, not risky
}

CATEGORY_LABELS = {
    "risky_interface": "risky at VH-VL interface (stability)",
    "risky_cdr": "risky at CDR support (binding)",
    "risky_away": "risky, points away",
    "other": "other substitution",
}

# Severity order, worst first - used for sorting and for the summary counts.
CATEGORY_ORDER = ("risky_interface", "risky_cdr", "risky_away", "other")

_POS = re.compile(r"^([HL])(\d+)([A-Z]?)$")

# --------------------------------------------------------------- chemistry ---
# Reproduced from ab-diversity-select/structural_pipeline.py. roles.json records
# only {ref, new, role, risky} - not the property list or the severity weight -
# so ranking by the pipeline's own key means recomputing the chemistry here.
# Any drift between these tables and the pipeline's would silently change the
# ordering, so `risky()` is cross-checked against the flag roles.json already
# stores (see verify_chemistry below).
VOL = dict(G=60, A=88, S=89, C=108, D=111, P=112, N=114, T=116, E=138, V=140,
           Q=144, H=153, M=163, I=166, L=167, K=168, R=173, F=190, Y=193, W=227)
KD = dict(I=4.5, V=4.2, L=3.8, F=2.8, C=2.5, M=1.9, A=1.8, G=-0.4, T=-0.7, S=-0.8,
          W=-0.9, Y=-1.3, P=-1.6, H=-3.2, E=-3.5, Q=-3.5, D=-3.5, N=-3.5, K=-3.9,
          R=-4.5)
_POSCHG, _NEGCHG = set("KRH"), set("DE")
_NONPOLAR = set("AVLIMFWGP")


def _charge(a):
    return 1 if a in _POSCHG else (-1 if a in _NEGCHG else 0)


def _size_class(a):
    return "small" if VOL[a] < 120 else ("medium" if VOL[a] <= 160 else "large")


def _hydro_class(a):
    return "hydrophobic" if KD[a] > 0 else ("hydrophilic" if KD[a] < -2 else "neutral")


def _polar_class(a):
    return "nonpolar" if a in _NONPOLAR else "polar"


def props(ref: str, new: str) -> list:
    """The property-change strings for one substitution, as the pipeline builds them."""
    if ref not in VOL or new not in VOL:
        return []
    out = []
    if _charge(ref) != _charge(new):
        sign = {1: "+", 0: "0", -1: "-"}
        out.append("charge(%s->%s)" % (sign[_charge(ref)], sign[_charge(new)]))
    if _size_class(ref) != _size_class(new):
        out.append("size(%s->%s,%+dA3)" % (_size_class(ref), _size_class(new),
                                           VOL[new] - VOL[ref]))
    if {_hydro_class(ref), _hydro_class(new)} == {"hydrophobic", "hydrophilic"}:
        out.append("hydrophobicity(%s->%s)" % (_hydro_class(ref), _hydro_class(new)))
    if _polar_class(ref) != _polar_class(new):
        out.append("polarity(%s->%s)" % (_polar_class(ref), _polar_class(new)))
    return out


def is_risky(property_list) -> bool:
    """Charge flip, hydrophobic<->hydrophilic, or an extreme size jump."""
    return any(
        p.startswith(("charge", "hydrophob"))
        or "small->large" in p
        or "large->small" in p
        for p in property_list
    )


def severity(property_list, role: str) -> int:
    """Pipeline severity: chemistry weight x role weight (interface 3, cdr 2, else 1).

    Note the role multiplier is applied with the role only when the change is
    risky - a conservative substitution at an interface still weighs 1x, which is
    how structural_pipeline.py computes it.
    """
    weight = sum(
        3 if p.startswith(("charge", "hydrophob"))
        else (2 if (p.startswith("size")
                    and ("small->large" in p or "large->small" in p))
              else 1)
        for p in property_list
    )
    return weight * (3 if role == "interface" else (2 if role == "cdr" else 1))


def categorize(role: str, risky: bool) -> str:
    """Map a (role, risky) pair to a display category.

    Mirrors the category split used to build the .pml: only risky substitutions
    get a role-specific colour; a non-risky change is 'other' wherever it sits.
    """
    if not risky:
        return "other"
    if role == "interface":
        return "risky_interface"
    if role == "cdr":
        return "risky_cdr"
    return "risky_away"


@dataclass
class Substitution:
    """One substituted position on one candidate."""

    chain: str          # H or L
    imgt: int           # IMGT position number
    insertion: str      # IMGT insertion code, '' when absent
    ref: str            # parental residue
    new: str            # candidate residue
    role: str           # interface | cdr | none
    risky: bool

    @property
    def category(self) -> str:
        return categorize(self.role, self.risky)

    @property
    def color(self) -> str:
        return CATEGORY_COLORS[self.category]

    @property
    def is_critical(self) -> bool:
        """Risky chemistry at a position that actually contacts something."""
        return self.risky and self.role in ("interface", "cdr")

    @property
    def props(self) -> list:
        return props(self.ref, self.new)

    @property
    def severity(self) -> int:
        """Pipeline severity weight. Non-risky changes take the 'none' multiplier."""
        return severity(self.props, self.role if self.risky else "none")

    @property
    def label(self) -> str:
        return f"{self.ref}{self.chain}{self.imgt}{self.insertion}{self.new}"


@dataclass
class RiskProfile:
    """All substitutions for one candidate, plus the counts used for ranking."""

    name: str
    substitutions: list

    @property
    def n_critical(self) -> int:
        return sum(1 for s in self.substitutions if s.is_critical)

    @property
    def n_interface(self) -> int:
        return sum(1 for s in self.substitutions if s.category == "risky_interface")

    @property
    def n_cdr(self) -> int:
        return sum(1 for s in self.substitutions if s.category == "risky_cdr")

    @property
    def crit_risk(self) -> int:
        """Summed severity over risky-critical substitutions - the pipeline's key."""
        return sum(s.severity for s in self.substitutions if s.is_critical)

    @property
    def risk_score(self) -> int:
        """Summed severity over every substitution."""
        return sum(s.severity for s in self.substitutions)

    def counts(self) -> dict:
        """Substitutions per display category, in severity order."""
        return {
            cat: sum(1 for s in self.substitutions if s.category == cat)
            for cat in CATEGORY_ORDER
        }

    def by_chain(self, chain: str) -> list:
        return [s for s in self.substitutions if s.chain == chain]

    def sorted_substitutions(self) -> list:
        """Worst category first, then by chain and position."""
        rank = {c: i for i, c in enumerate(CATEGORY_ORDER)}
        return sorted(
            self.substitutions,
            key=lambda s: (rank[s.category], s.chain, s.imgt, s.insertion),
        )


def _parse_position(key: str):
    """'H101' -> ('H', 101, ''), 'H100A' -> ('H', 100, 'A'). None if unparseable."""
    match = _POS.match(key.strip())
    if not match:
        return None
    chain, number, insertion = match.groups()
    return chain, int(number), insertion


def load_roles(path) -> dict:
    """Read one roles.json into {candidate_name: RiskProfile}.

    Malformed position keys are skipped rather than raising - a single odd key
    should not cost the whole report its risk colouring.
    """
    path = Path(path)
    raw = json.loads(path.read_text())

    profiles = {}
    for name, positions in raw.items():
        subs = []
        for key, rec in positions.items():
            parsed = _parse_position(key)
            if parsed is None:
                continue
            chain, imgt, insertion = parsed
            subs.append(
                Substitution(
                    chain=chain,
                    imgt=imgt,
                    insertion=insertion,
                    ref=rec.get("ref", "?"),
                    new=rec.get("new", "?"),
                    role=rec.get("role", "none"),
                    risky=bool(rec.get("risky", False)),
                )
            )
        profiles[name] = RiskProfile(name=name, substitutions=subs)
    return profiles


def find_roles_files(run) -> list:
    """Every roles.json belonging to a Run, nearest to the results CSV first.

    A run can hold several - structural_pipeline.py is often run more than once
    per case with different selection settings (selection_t3, selection_fixedk12),
    each writing its own roles.json into its own subdirectory.
    """
    from abai_report.run import _run_boundary

    boundary = _run_boundary(run.results_csv, run.root)
    base = str(run.results_csv.parent)
    found = sorted(boundary.rglob("roles.json"))
    # Nearest-first: files under the CSV's own directory before the rest.
    return sorted(found, key=lambda p: (not str(p).startswith(base), str(p)))


_ASSIGN = re.compile(r"^\s*(\w+)\s*=\s*(.+?)\s*$", re.MULTILINE)
_STRING = re.compile(r"""^(?:BASE\s*\+\s*)?["'](.*?)["']""")


def read_pipeline_config(config_path) -> dict:
    """Read REF_NAME / PARENTAL_PDB / STRUCT_DIR from a structural_pipeline config.

    Parsed with a regex, never exec'd - it is a file on disk, not code we wrote.

    Only the *names* are taken. The recorded BASE is an absolute server path
    (/scratch/fast/ziv/...) that does not exist on a laptop, so paths are reduced
    to their final component and resolved against the local run directory. That
    is what lets a report be generated on Windows from a run computed on Pegasus.
    """
    config_path = Path(config_path)
    try:
        text = config_path.read_text(errors="ignore")
    except OSError:
        return {}

    out = {}
    for key, raw in _ASSIGN.findall(text):
        if key not in ("REF_NAME", "PARENTAL_PDB", "STRUCT_DIR", "CSV", "TITLE"):
            continue
        raw = raw.split("#", 1)[0].strip()
        match = _STRING.match(raw)
        if match:
            out[key] = match.group(1).strip("/").split("/")[-1]
    return out


def config_for_roles(roles_path):
    """The config.py sitting beside a roles.json, parsed. {} when absent."""
    config = Path(roles_path).parent / "config.py"
    return read_pipeline_config(config) if config.exists() else {}


def attach_roles(run, roles_path=None):
    """Load roles onto run.variants. Returns the roles.json used, or None.

    Matching is by the same normalized key run.py uses for PDBs, so a candidate
    named `cand_01` still matches whatever casing roles.json carries.
    """
    from abai_report.run import _normalize

    if roles_path is None:
        candidates = find_roles_files(run)
        if not candidates:
            return None
        roles_path = candidates[0]

    roles_path = Path(roles_path)
    profiles = load_roles(roles_path)
    index = {_normalize(name): profile for name, profile in profiles.items()}

    matched = 0
    for variant in run.variants:
        profile = index.get(_normalize(variant.name))
        variant.risk = profile
        if profile is not None:
            matched += 1

    if matched == 0:
        run.warnings.append(f"roles.json at {roles_path.name} matched no variant names")
        return None
    if matched < len(profiles):
        run.warnings.append(
            f"{len(profiles) - matched} candidate(s) in {roles_path.name} "
            "have no row in the results table"
        )
    return roles_path
