"""Agentic (SDK-backed) troubleshooting wrappers around the LICHEN tools."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_lichen_score, execute_run_lichen

_RUN_SPEC = AgenticToolSpec(
    tool_name="run_lichen",
    tool_description="Generate light-chain sequences for a heavy chain (or a shared light for a bispecific pair) with LICHEN.",
    executor=execute_run_lichen,
    troubleshooting_notes=(
        "- 'LICHEN model weights not found' is an environment/setup problem (the weights file must be "
        "downloaded from Zenodo onto disk) — not fixable by adjusting parameters and retrying.\n"
        "- filtering=['Humatch'] is roughly 10x slower than the default — a long runtime with that option "
        "set is expected, not a hang.\n"
        "- Bispecific mode (heavy passed as a list) requires EXACTLY 2 heavy sequences; any other count "
        "is a caller input error.\n"
        "- numbering_scheme must be 'IMGT' or 'Kabat' exactly."
    ),
)

_SCORE_SPEC = AgenticToolSpec(
    tool_name="lichen_score",
    tool_description="Score existing VH/VL pairings with LICHEN (log_likelihood + perplexity).",
    executor=execute_lichen_score,
    troubleshooting_notes=(
        "- Every entry in `pairs` needs both 'heavy' and 'light'; a missing chain on any pair is a "
        "caller input error, not a tool bug.\n"
        "- log_likelihood is a SUM over the light chain and is not comparable across lights of different "
        "length; use perplexity (length-normalised) for cross-length comparisons — this is a usage note "
        "for your summary, not something to retry over."
    ),
)


def execute_run_lichen_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_run_lichen."""
    return run_agentic_tool(_RUN_SPEC, task or default_task_prompt(_RUN_SPEC, kwargs))


def execute_lichen_score_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_lichen_score."""
    return run_agentic_tool(_SCORE_SPEC, task or default_task_prompt(_SCORE_SPEC, kwargs))
