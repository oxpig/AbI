"""Agentic (SDK-backed) troubleshooting wrapper around execute_run_antifold."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_run_antifold

_SPEC = AgenticToolSpec(
    tool_name="run_antifold",
    tool_description="Generate CDR sequence variants from a structure with AntiFold inverse folding.",
    executor=execute_run_antifold,
    troubleshooting_notes=(
        "- Requires a PDB with chains literally named 'H' and 'L' — a missing-chain or parse error "
        "usually means the input PDB doesn't use that naming, not that the tool is broken.\n"
        "- The 5-minute timeout scales with num_sequences; on a timeout, retry with a smaller "
        "num_sequences rather than the identical call.\n"
        "- `regions` controls which CDRs are redesigned (e.g. 'CDR1 CDR2 CDR3' or a subset) — an "
        "unexpectedly small number of variants can mean the region string was too narrow, not a bug.\n"
        "- Each call draws a fresh random seed unless one is passed; do not assume two calls should "
        "produce identical output."
    ),
)


def execute_run_antifold_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_run_antifold."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
