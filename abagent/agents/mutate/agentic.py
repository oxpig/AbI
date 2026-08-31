"""Agentic (SDK-backed) troubleshooting wrapper around execute_mutate_sequence."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_mutate_sequence

_SPEC = AgenticToolSpec(
    tool_name="mutate_sequence",
    tool_description="Apply IMGT-numbered point mutations (e.g. 'D30N, E95Q') to an antibody sequence.",
    executor=execute_mutate_sequence,
    troubleshooting_notes=(
        "- A mutation failing because the position 'has X, not Y' means the caller's assumed original "
        "amino acid is wrong — re-check it against a fresh anarci_number call rather than retrying the "
        "same mutation string. Do not silently change the requested original/new amino acids yourself; "
        "report the mismatch.\n"
        "- 'IMGT position not found' usually means that position doesn't exist in this particular "
        "sequence (e.g. a short CDR3) — this is a legitimate outcome, not a bug.\n"
        "- mutations_failed entries are not tool errors; they are per-mutation validation results — "
        "report the full applied/failed breakdown rather than a single success/fail verdict."
    ),
)


def execute_mutate_sequence_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_mutate_sequence."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
