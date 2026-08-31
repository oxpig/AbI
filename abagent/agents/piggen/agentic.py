"""Agentic (SDK-backed) troubleshooting wrapper around execute_run_piggen."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_run_piggen

_SPEC = AgenticToolSpec(
    tool_name="run_piggen",
    tool_description="Generate or score antibody sequences with p-IgGen. heavy-only/light-only generate the partner chain; both scores the pair; neither generates de novo.",
    executor=execute_run_piggen,
    troubleshooting_notes=(
        "- Inputs with characters outside p-IgGen's 26-token vocabulary are REJECTED, not coerced (the "
        "model has no unk token). This is a legitimate input-validation error — report it, do not strip "
        "characters and retry.\n"
        "- bottom_n_percent only has an effect on de novo generation (heavy and light both omitted) AND "
        "only when n >= 100; if it silently had no effect elsewhere, that's documented in the `notes` "
        "field, not a bug.\n"
        "- Runtime scales roughly linearly with n (timeout = max(600, 20*n) seconds); a timeout on a "
        "large n should be retried with a smaller n, not the identical call.\n"
        "- 'n_generated' < n is normal: p-IgGen discards generations that fail its own start/end-token "
        "validation. A moderate shortfall is not a failure worth retrying over."
    ),
)


def execute_run_piggen_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_run_piggen."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
