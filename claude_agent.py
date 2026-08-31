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

# Tool functions, one import per agent directory. Each agent exposes both
# the plain deterministic execute_<tool>() and an opt-in, SDK-agent-backed
# execute_<tool>_agentic() with autonomous troubleshooting (see
# abagent/core/agentic.py). The _agentic variants need the optional
# claude-agent-sdk dependency only at call time, not at import time.
from abagent.agents.anarci import execute_anarci_number, execute_anarci_number_agentic
from abagent.agents.anarcii import execute_anarcii_number, execute_anarcii_number_agentic
from abagent.agents.liabilities import (
    execute_check_liabilities,
    execute_check_liabilities_agentic,
    execute_suggest_liability_fixes,
    execute_suggest_liability_fixes_agentic,
)
from abagent.agents.mutate import execute_mutate_sequence, execute_mutate_sequence_agentic
from abagent.agents.humatch import (
    execute_humatch_classify,
    execute_humatch_classify_agentic,
    execute_humatch_humanise,
    execute_humatch_humanise_agentic,
)
from abagent.agents.humab import execute_run_humab, execute_run_humab_agentic
from abagent.agents.structure import execute_predict_structure, execute_predict_structure_agentic
from abagent.agents.tap import execute_run_tap, execute_run_tap_agentic
from abagent.agents.antifold import execute_run_antifold, execute_run_antifold_agentic
from abagent.agents.ablang import execute_ablang_restore, execute_ablang_restore_agentic
from abagent.agents.ablang2 import execute_ablang2_score, execute_ablang2_score_agentic
from abagent.agents.lichen import (
    execute_lichen_score,
    execute_lichen_score_agentic,
    execute_run_lichen,
    execute_run_lichen_agentic,
)
from abagent.agents.piggen import execute_run_piggen, execute_run_piggen_agentic
from abagent.agents.space2 import execute_run_space2, execute_run_space2_agentic
from abagent.agents.paragraph import execute_run_paragraph, execute_run_paragraph_agentic
from abagent.agents.itsflexible import execute_run_itsflexible, execute_run_itsflexible_agentic
from abagent.agents.scalop import execute_run_scalop, execute_run_scalop_agentic
from abagent.agents.kasearch import execute_run_kasearch, execute_run_kasearch_agentic

from abagent.sandbox import execute_python

from abagent.memory import (
    execute_memory_compare,
    execute_memory_list,
    execute_memory_recall,
    execute_memory_store,
)

__all__ = [
    "execute_anarci_number",
    "execute_anarci_number_agentic",
    "execute_anarcii_number",
    "execute_anarcii_number_agentic",
    "execute_check_liabilities",
    "execute_check_liabilities_agentic",
    "execute_suggest_liability_fixes",
    "execute_suggest_liability_fixes_agentic",
    "execute_mutate_sequence",
    "execute_mutate_sequence_agentic",
    "execute_humatch_classify",
    "execute_humatch_classify_agentic",
    "execute_humatch_humanise",
    "execute_humatch_humanise_agentic",
    "execute_run_humab",
    "execute_run_humab_agentic",
    "execute_predict_structure",
    "execute_predict_structure_agentic",
    "execute_run_tap",
    "execute_run_tap_agentic",
    "execute_run_antifold",
    "execute_run_antifold_agentic",
    "execute_ablang_restore",
    "execute_ablang_restore_agentic",
    "execute_ablang2_score",
    "execute_ablang2_score_agentic",
    "execute_run_lichen",
    "execute_run_lichen_agentic",
    "execute_lichen_score",
    "execute_lichen_score_agentic",
    "execute_run_piggen",
    "execute_run_piggen_agentic",
    "execute_run_space2",
    "execute_run_space2_agentic",
    "execute_run_paragraph",
    "execute_run_paragraph_agentic",
    "execute_run_itsflexible",
    "execute_run_itsflexible_agentic",
    "execute_run_scalop",
    "execute_run_scalop_agentic",
    "execute_run_kasearch",
    "execute_run_kasearch_agentic",
    "execute_python",
    "execute_memory_store",
    "execute_memory_recall",
    "execute_memory_list",
    "execute_memory_compare",
    "execute_think",
]
