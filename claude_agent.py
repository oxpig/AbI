# claude_agent.py
#
# Backward-compatible re-export shim. The actual tool implementations live in
# the `abagent` package, organized one directory per wrapped tool
# (abagent/agents/<tool>/tool.py) plus shared infrastructure in abagent/core/.
# See abagent/__init__.py for the package layout.
#
# Every skill, CLAUDE.md example, and test in this repo invokes tools as
# `from claude_agent import execute_<tool>`, so this module keeps that surface
# working unchanged while the implementation is organized underneath it.

# Shared constants (kept importable here for anything that referenced them
# directly on claude_agent, e.g. ad hoc scripts or notebooks).
from abagent.core.env import (
    HUMAB_DAT_IN_CONTAINER,
    HUMAB_MODELS_DIR,
    LICHEN_WEIGHTS,
    MEMORY_FILE,
    TAP_SINGULARITY_IMAGE,
)
from abagent.core.liabilities_data import LIABILITIES, SAFE_FIXES
from abagent.core.numbering import (
    ALL_CDRS,
    CDRS_VERNIERS,
    CHAIN_TYPE_NAMES,
    IMGT_CDR1,
    IMGT_CDR2,
    IMGT_CDR3,
    IMGT_VERNIERS,
)
from abagent.core.think import execute_think

# Tool functions, one import per agent directory.
from abagent.agents.anarci import execute_anarci_number
from abagent.agents.anarcii import execute_anarcii_number
from abagent.agents.liabilities import execute_check_liabilities, execute_suggest_liability_fixes
from abagent.agents.mutate import execute_mutate_sequence
from abagent.agents.humatch import execute_humatch_classify, execute_humatch_humanise
from abagent.agents.humab import execute_run_humab
from abagent.agents.structure import execute_predict_structure
from abagent.agents.tap import execute_run_tap
from abagent.agents.antifold import execute_run_antifold
from abagent.agents.ablang import execute_ablang_restore
from abagent.agents.ablang2 import execute_ablang2_score
from abagent.agents.lichen import execute_lichen_score, execute_run_lichen
from abagent.agents.piggen import execute_run_piggen
from abagent.agents.space2 import execute_run_space2
from abagent.agents.paragraph import execute_run_paragraph
from abagent.agents.itsflexible import execute_run_itsflexible
from abagent.agents.scalop import execute_run_scalop
from abagent.agents.kasearch import execute_run_kasearch

from abagent.sandbox import execute_python

from abagent.memory import (
    execute_memory_compare,
    execute_memory_list,
    execute_memory_recall,
    execute_memory_store,
)

__all__ = [
    "execute_anarci_number",
    "execute_anarcii_number",
    "execute_check_liabilities",
    "execute_suggest_liability_fixes",
    "execute_mutate_sequence",
    "execute_humatch_classify",
    "execute_humatch_humanise",
    "execute_run_humab",
    "execute_predict_structure",
    "execute_run_tap",
    "execute_run_antifold",
    "execute_ablang_restore",
    "execute_ablang2_score",
    "execute_run_lichen",
    "execute_lichen_score",
    "execute_run_piggen",
    "execute_run_space2",
    "execute_run_paragraph",
    "execute_run_itsflexible",
    "execute_run_scalop",
    "execute_run_kasearch",
    "execute_python",
    "execute_memory_store",
    "execute_memory_recall",
    "execute_memory_list",
    "execute_memory_compare",
    "execute_think",
]
