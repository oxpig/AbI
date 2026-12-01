"""Regression check after the torch 2.3.1 -> 2.7.1 move.

Every tool that touches torch, torch_scatter, torch_geometric or TensorFlow,
run for real rather than imported. antifold and ITsFlexible matter most: both
had pinned dependencies that are now overridden.

Usage:  python tests/regression_check.py [path/to/antibody.pdb]
A PDB is predicted first when none is given.
"""
import os
import sys
import traceback

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

HEAVY = ("QVQLVQSGAEVKKPGASVKVSCKASGYTFTSYAMHWVRQAPGQRLEWMGWINAGNGNTKYSQKFQ"
         "GRVTITRDTSASTAYMELSSLRSEDTAVYYCARDRGYTWFDYWGQGTLVTVSS")
LIGHT = ("DIQMTQSPSSLSASVGDRVTITCRASQSISSYLNWYQQKPGKAPKLLIYAASSLQSGVPSRFSGS"
         "GSGTDFTLTISSLQPEDFATYYCQQSYSTPPTFGQGTKVEIK")

results = []


def check(label, fn):
    try:
        results.append(("PASS", label, fn()))
    except Exception as exc:
        results.append(("FAIL", label, f"{type(exc).__name__}: {exc}"))
        traceback.print_exc(file=sys.stderr)


def ok(result, what):
    if not result.get("success"):
        raise RuntimeError(result.get("error", "no error given"))
    return what


pdb_path = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else None

if pdb_path is None:
    from claude_agent import execute_predict_structure
    r = execute_predict_structure(heavy=HEAVY, light=LIGHT)
    if not r.get("success"):
        print("could not predict a structure to test with:", r.get("error"))
        sys.exit(1)
    pdb_path = r["pdb_file"]
print(f"structure: {pdb_path}\n")


def antifold():
    """torch_scatter + torch_geometric, the pair most at risk from the bump."""
    from claude_agent import execute_run_antifold
    r = execute_run_antifold(pdb_file=pdb_path, num_sequences=2,
                             temperature=0.2, regions="CDR3")
    return ok(r, f"antifold ok, keys {list(r)[:4]}")


def itsflexible():
    """Pinned pandas/lightning/sklearn, all overridden."""
    from claude_agent import execute_run_itsflexible
    r = execute_run_itsflexible(pdb_file=pdb_path, chain="H")
    return ok(r, f"itsflexible ok, keys {list(r)[:4]}")


def paragraph():
    from claude_agent import execute_run_paragraph
    r = execute_run_paragraph(pdb_file=pdb_path)
    return ok(r, f"paragraph ok, keys {list(r)[:4]}")


def lichen():
    """TensorFlow via Humatch internals, plus torch."""
    from claude_agent import execute_run_lichen
    r = execute_run_lichen(heavy=HEAVY, n=2)
    return ok(r, f"lichen ok, keys {list(r)[:4]}")


def piggen():
    from claude_agent import execute_run_piggen
    r = execute_run_piggen(heavy=HEAVY, light=LIGHT, n=2)
    return ok(r, f"p-IgGen ok, keys {list(r)[:4]}")


def ablang():
    from claude_agent import execute_ablang_restore
    r = execute_ablang_restore(sequence=HEAVY, chain_type="heavy")
    return ok(r, f"ablang_restore ok, keys {list(r)[:4]}")


def humatch_humanise():
    from claude_agent import execute_humatch_humanise
    r = execute_humatch_humanise(heavy=HEAVY, light=LIGHT)
    return ok(r, f"humatch_humanise ok, keys {list(r)[:4]}")


check("run_antifold", antifold)
check("run_itsflexible", itsflexible)
check("run_paragraph", paragraph)
check("run_lichen", lichen)
check("run_piggen", piggen)
check("ablang_restore", ablang)
check("humatch_humanise", humatch_humanise)

print("\n" + "=" * 72)
import torch
print(f"REGRESSION RESULTS (torch {torch.__version__})")
print("=" * 72)
for status, label, detail in results:
    print(f"{status}  {label}")
    print(f"      {detail}")
failed = [r for r in results if r[0] == "FAIL"]
print("=" * 72)
print(f"{len(results) - len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)
