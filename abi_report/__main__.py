"""CLI: python -m abi_report <run_dir_or_csv> [-o report.html]

Read-only against the run directory - the report is written wherever -o points,
defaulting to report.html in the current directory rather than into the run.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from abi_report.render import DEFAULT_MAX_STRUCTURES, render
from abi_report.roles import attach_roles, config_for_roles
from abi_report.run import discover, parse_run


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="abi_report", description=__doc__)
    ap.add_argument("target", help="run directory, or a results CSV")
    ap.add_argument("-o", "--out", default="report.html", help="output HTML path")
    ap.add_argument("--roles", default=None, help="specific roles.json to use")
    ap.add_argument("--parental", default=None, help="reference PDB to superpose onto")
    ap.add_argument("--ref", default=None,
                    help="reference variant name (default: REF_NAME from config.py)")
    ap.add_argument(
        "--max-structures",
        type=int,
        default=DEFAULT_MAX_STRUCTURES,
        help="how many structures to inline, riskiest first",
    )
    ap.add_argument("--list", action="store_true", help="list runs found and exit")
    ap.add_argument("--patches", action="store_true",
                    help="render TAP's developability flags and the patch "
                         "residues behind them; target is a TAP output "
                         "directory (the one holding Final_Models)")
    ap.add_argument("--name", default=None,
                    help="with --patches, narrow the page to one antibody "
                         "(default: every antibody in the run, to compare)")
    args = ap.parse_args(argv)

    target = Path(args.target)

    if args.patches:
        from abi_report import patches
        out = "patches.html" if args.out == "report.html" else args.out
        try:
            written = patches.render(target, out, args.name,
                                     args.max_structures)
        except (FileNotFoundError, ValueError, OSError) as exc:
            print(exc, file=sys.stderr)
            return 1
        print(f"wrote {written}")
        return 0

    if target.is_file():
        runs = [r for r in [parse_run(target, root=target.parent)] if r]
    else:
        runs = discover(target)

    if not runs:
        print(f"no variant tables found under {target}", file=sys.stderr)
        return 1

    if args.list:
        for r in runs:
            print(f"{len(r.variants):>4} variants  {r.n_with_structure:>4} pdb  {r.label}")
        return 0

    # Prefer the run with the most structures - that is the one worth looking at.
    run = max(runs, key=lambda r: (r.n_with_structure, len(r.variants)))
    if len(runs) > 1:
        print(f"{len(runs)} tables found; rendering {run.label}")
        print("(use --list to see all, or pass a CSV directly)")

    roles_used = attach_roles(run, args.roles)
    print(f"roles: {roles_used if roles_used else 'none found - risk colouring disabled'}")

    # The reference must match the one structural_pipeline.py used, or risk
    # categories and sequence differences end up counted from different baselines.
    cfg = config_for_roles(roles_used) if roles_used else {}
    ref_name = args.ref or cfg.get("REF_NAME")
    ref_pdb_name = cfg.get("PARENTAL_PDB")
    if ref_name:
        print(f"reference: {ref_name}"
              + (f" ({ref_pdb_name})" if ref_pdb_name else "")
              + ("  [from config.py]" if not args.ref else "  [--ref]"))

    out = render(run, args.out, max_structures=args.max_structures,
                 parental_pdb=args.parental, ref_name=ref_name,
                 ref_pdb_name=ref_pdb_name)
    size_mb = out.stat().st_size / 1e6
    print(f"wrote {out}  ({size_mb:.1f} MB)")
    for w in run.warnings:
        print(f"  ! {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
