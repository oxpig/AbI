"""Agentic (SDK-backed) troubleshooting wrapper around execute_run_kasearch."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_run_kasearch

_SPEC = AgenticToolSpec(
    tool_name="run_kasearch",
    tool_description="Search the OAS antibody repertoire for the most similar sequences with KA-Search.",
    executor=execute_run_kasearch,
    troubleshooting_notes=(
        "- The default `database` is the 'tiny' OAS slice and is human-heavy-only, which can look like "
        "no good hits for a non-human or light-chain query — that's a database-coverage issue, not a "
        "tool bug; retry with a wider database (the 'small' or full slice) rather than the identical call.\n"
        "- local_oas_path already points at a shared OPIG mirror to avoid HTTP 404s from retired OAS "
        "studies; if metadata lookups still fail, that's likely a genuinely missing/retired study, not "
        "something fixable by retrying.\n"
        "- Runtime is dominated by n_jobs-parallelised metadata lookup, not the DB scan itself — a slow "
        "call with a low n_jobs is not a hang; consider raising n_jobs before assuming failure."
    ),
)


def execute_run_kasearch_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_run_kasearch."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
