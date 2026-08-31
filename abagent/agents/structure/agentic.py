"""Agentic (SDK-backed) troubleshooting wrapper around execute_predict_structure."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_predict_structure

_SPEC = AgenticToolSpec(
    tool_name="predict_structure",
    tool_description="Predict antibody structure with ABodyBuilder2 (ImmuneBuilder), single pair or batch.",
    executor=execute_predict_structure,
    troubleshooting_notes=(
        "- Batch mode does not raise on a per-antibody failure; it continues and records "
        "{'success': False, 'error': ...} for that entry inside the results list while the overall call "
        "still reports success=True. Check every entry in `results`, not just the top-level success flag, "
        "before reporting the batch as fully successful.\n"
        "- Single mode falls back from the CLI to the ImmuneBuilder Python API automatically if the CLI "
        "binary isn't found — an 'ImmuneBuilder not installed' error means neither path is available, "
        "which is an environment problem, not something to retry.\n"
        "- A 5-minute single-mode timeout on an unusually long sequence pair is a real timeout; there is "
        "no parameter here to extend it, so report the timeout rather than retrying identically."
    ),
)


def execute_predict_structure_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_predict_structure."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
