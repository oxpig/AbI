"""Cluster paths and other repo-wide configuration.

All paths that used to be computed relative to claude_agent.py's own
directory are now anchored to REPO_ROOT (the checkout root, two levels up
from this file: core/ -> abagent/ -> repo root), so they keep resolving
correctly regardless of which agent module triggers the import.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

TAP_SINGULARITY_IMAGE = "/opig-shared/datasets/SAbBox/singularity/sabbox.sif"
MEMORY_FILE = "antibody_memory.json"
LICHEN_WEIGHTS = "/scratch/fast/ziv/ABagent/models/lichen_model_weights.pt"

# Hu-mAb (Marks et al., 2021) ships inside the SAbBox container (same image as
# TAP) but its trained Random-Forest models are NOT baked in — the container
# resolves them from <humab pkg>/dat, which is empty. We keep the .pkl models
# on disk and bind-mount them into that path at run time. Directory must
# contain hv1-7.pkl, kv1-6.pkl, lv1-10.pkl and kappa_lambda_classifier_100.pkl.
HUMAB_MODELS_DIR = str(REPO_ROOT / "sabbox_local" / "data" / "humab_models")
HUMAB_DAT_IN_CONTAINER = "/sabdab-sabpred/code/lib/python/humab/dat"
