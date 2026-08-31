"""Agentic (SDK-backed) troubleshooting wrapper around execute_run_scalop."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_run_scalop

_SPEC = AgenticToolSpec(
    tool_name="run_scalop",
    tool_description="Assign canonical CDR loop forms from sequence with SCALOP.",
    executor=execute_run_scalop,
    troubleshooting_notes=(
        "- 'SCALOP returned no results' typically means the input isn't a valid antibody sequence for "
        "SCALOP's purposes — that is a legitimate finding, not a tool failure to retry around."
    ),
)


def execute_run_scalop_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_run_scalop."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
