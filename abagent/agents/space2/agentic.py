"""Agentic (SDK-backed) troubleshooting wrapper around execute_run_space2."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_run_space2

_SPEC = AgenticToolSpec(
    tool_name="run_space2",
    tool_description="Cluster antibodies by structural CDR similarity (RMSD or DTW) with SPACE2.",
    executor=execute_run_space2,
    troubleshooting_notes=(
        "- Requires at least 2 PDB files; fewer is a caller input error, not a tool bug.\n"
        "- On some environments, running with the default parallel n_jobs can crash or hang due to a "
        "known numba/joblib worker-process incompatibility in SPACE2's clustering kernel — if a call "
        "with n_jobs left at its default fails oddly (not a clean PDB-not-found error), retry once with "
        "n_jobs=1 before concluding the tool itself is broken.\n"
        "- d_metric='rmsd' rejects a length_tolerance above 1 — if you need to compare antibodies with "
        "differing CDR lengths more loosely, use d_metric='dtw' instead of forcing rmsd."
    ),
)


def execute_run_space2_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_run_space2."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
