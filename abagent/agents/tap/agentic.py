"""Agentic (SDK-backed) troubleshooting wrapper around execute_run_tap."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_run_tap

_SPEC = AgenticToolSpec(
    tool_name="run_tap",
    tool_description="Run TAP (Therapeutic Antibody Profiler) developability analysis, single pair or batch, inside a Singularity container.",
    executor=execute_run_tap,
    troubleshooting_notes=(
        "- The container is run with --containall, so its /tmp is a small tmpfs: a batch of roughly "
        "30-50+ antibodies can exhaust it and fail with 'No space left on device'. If you see that, split "
        "the batch into two (or more) smaller calls of about half the size rather than retrying identically.\n"
        "- Scores very close to a TAP flag threshold can flip by a small margin between runs — that is "
        "expected non-determinism, not a tool bug; do not chase it with repeated retries.\n"
        "- A timeout on a large batch scales with batch size and ncores — reduce ncores or split the batch "
        "before retrying, rather than just re-running the same call and hoping.\n"
        "- 'Singularity not available' / image-not-found errors are environment problems that no "
        "parameter change will fix; report them plainly."
    ),
)


def execute_run_tap_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_run_tap: an SDK agent runs TAP and
    autonomously troubleshoots batch-size/container failures instead of
    just returning the raw error."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
