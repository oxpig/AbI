#!/usr/bin/env bash
# ABagent — one-shot environment setup.
#
#   bash setup_env.sh            # creates the "abagent" env
#   bash setup_env.sh myenvname  # creates it under a different name
#
# Equivalent to:
#   conda env create -f environment.yml
#   conda activate abagent
#   bash install_extras.sh

set -euo pipefail

ENV_NAME="${1:-abagent}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Prefer mamba (much faster) when available.
if command -v mamba >/dev/null 2>&1; then
    CONDA_BIN=mamba
elif command -v conda >/dev/null 2>&1; then
    CONDA_BIN=conda
else
    echo "ERROR: neither mamba nor conda found on PATH." >&2
    exit 1
fi

echo "==> Creating environment '$ENV_NAME' with $CONDA_BIN (this pulls ~6 GB, mostly torch/tensorflow)"
"$CONDA_BIN" env create -n "$ENV_NAME" -f "$HERE/environment.yml"

# Activate inside this non-interactive shell.
# shellcheck disable=SC1091
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "$ENV_NAME"

echo "==> Installing pinned-conflict packages (--no-deps)"
bash "$HERE/install_extras.sh"

cat <<EOF

============================================================
Environment '$ENV_NAME' is ready.

  conda activate $ENV_NAME
  cd $HERE
  PYTHONPATH=$HERE python -c "from claude_agent import execute_anarci_number"

Note: run_tap and run_humab additionally require the Singularity
image /opig-shared/datasets/SAbBox/singularity/sabbox.sif, which is
OPIG-internal and not installed by this script.
============================================================
EOF
