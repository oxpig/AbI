"""Agentic (SDK-backed) troubleshooting wrapper around execute_anarcii_number."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_anarcii_number

_SPEC = AgenticToolSpec(
    tool_name="anarcii_number",
    tool_description="Number a sequence with ANARCII (alignment-free; handles nanobodies/VHH, VNARs, TCRs, truncated scaffolds).",
    executor=execute_anarcii_number,
    troubleshooting_notes=(
        "- Passing a specific seq_type FORCES that model: seq_type='tcr' on a nanobody returns a spurious "
        "TCR chain type. If a result looks wrong for what the input is expected to be, retry with "
        "seq_type='unknown' (the default) rather than assuming the tool is broken.\n"
        "- chain_type 'H' covers both a conventional VH and a single-domain VHH/VNAR — if the caller needs "
        "to know which, retry with seq_type='vhh' to confirm.\n"
        "- A result with is_antibody=False and no chain_type is a legitimate finding, not a failure."
    ),
)


def execute_anarcii_number_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_anarcii_number with autonomous seq_type
    troubleshooting when a result looks inconsistent with the input."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
