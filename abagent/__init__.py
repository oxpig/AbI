"""ABagent — OPIG antibody engineering tool backends.

Package layout:
    core/     shared IMGT/numbering helpers, liability tables, config/paths
    agents/   one directory per wrapped tool ("subagent"), each exposing
              execute_<tool_name>() from its tool.py
    sandbox/  the sandboxed execute_python data-transformation tool
    memory/   the flat-file antibody memory store

`claude_agent.py` at the repo root re-exports every execute_* function from
here so existing invocations (`from claude_agent import execute_X`) keep
working unchanged.
"""

# Ensure the active venv's bin/ is on PATH so subprocess-based tools resolve.
# ANARCI shells out to `hmmscan` (HMMER); when this package is imported via
# the venv's python directly (not an activated venv), bin/ is otherwise
# absent from PATH and ANARCI silently fails with "not an antibody". This
# also covers the Humatch / ABodyBuilder CLIs and singularity. Idempotent,
# and runs once here since every submodule import goes through this file.
import os
import sys

_VENV_BIN = os.path.dirname(os.path.abspath(sys.executable))
if _VENV_BIN not in os.environ.get("PATH", "").split(os.pathsep):
    os.environ["PATH"] = _VENV_BIN + os.pathsep + os.environ.get("PATH", "")
