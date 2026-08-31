"""Agentic (SDK-backed) troubleshooting wrapper around execute_ablang2_score."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_ablang2_score

_SPEC = AgenticToolSpec(
    tool_name="ablang2_score",
    tool_description="Score or restore VH/VL sequences with AbLang2 (paired, NGL-focused). No mask_positions -> scoring mode; with masks -> restore mode.",
    executor=execute_ablang2_score,
    troubleshooting_notes=(
        "- At least one of heavy/light is required; a single chain is accepted (the missing side is "
        "treated as empty) — that is intended behavior, not a partial failure.\n"
        "- Whether mask_positions_heavy/mask_positions_light are set decides scoring vs restore mode; if "
        "the result looks like the wrong mode, check which was actually passed rather than assuming a bug.\n"
        "- A CUDA out-of-memory error can be worked around by falling back to CPU, at the cost of speed; "
        "there is no explicit device parameter here, so report the OOM rather than silently retrying "
        "identically."
    ),
)


def execute_ablang2_score_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_ablang2_score."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
