#!/usr/bin/env bash
# ABagent — post-install step for `environment.yml`.
#
# Run this AFTER `conda env create -f environment.yml` and `conda activate abagent`.
#
# These three packages declare hard "==" pins that contradict the rest of the
# stack (and each other), so they cannot be resolved in the same pip pass as
# everything else. See the comment block at the top of environment.yml.
# Installing them with --no-deps reproduces the reference environment exactly:
# the newer, tested versions of biopython/biopandas/pandas/lightning/etc. win.

set -euo pipefail

if [[ -z "${CONDA_PREFIX:-}" ]]; then
    echo "ERROR: no conda environment is active." >&2
    echo "       Run 'conda activate abagent' first." >&2
    exit 1
fi

echo "Installing pinned-conflict packages with --no-deps into: $CONDA_PREFIX"

# biopandas pins looseversion==1.1.2; the stack uses 1.3.0.
python -m pip install --no-deps biopandas==0.5.1

# antifold pins biopython==1.83; Humatch requires >=1.84. The stack uses 1.86.
python -m pip install --no-deps antifold==0.3.1

# ITsFlexible pins old biopandas/pandas/lightning/scikit-learn/pyarrow/tqdm.
# Vendored locally in the reference machine; installed here from upstream at the
# commit matching the reference environment.
python -m pip install --no-deps \
    "ITsFlexible @ git+https://github.com/fspoendlin/ITsFlexible.git@710600a39846c175eacca928ca18dadf804e2ad8"

echo
echo "Done. Verifying core imports..."
python - <<'PY'
import importlib, sys
mods = ["anarci", "anarcii", "torch", "ablang", "ablang2", "antifold",
        "Humatch", "lichen", "kasearch", "ImmuneBuilder", "biopandas",
        "pdbfixer", "openmm", "SPACE2", "scalop"]
bad = []
for m in mods:
    try:
        importlib.import_module(m)
    except Exception as e:
        bad.append(f"  {m}: {type(e).__name__}: {e}")
print(f"torch {getattr(sys.modules.get('torch'), '__version__', '?')} "
      f"| CUDA available: {sys.modules['torch'].cuda.is_available() if 'torch' in sys.modules else '?'}")
if bad:
    print("FAILED IMPORTS:")
    print("\n".join(bad))
    sys.exit(1)
print("All core imports OK.")
PY
