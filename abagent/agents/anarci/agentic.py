"""Agentic (SDK-backed) troubleshooting wrapper around execute_anarci_number."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_anarci_number

_SPEC = AgenticToolSpec(
    tool_name="anarci_number",
    tool_description="Number an antibody/TCR sequence with ANARCI (IMGT scheme); report chain type, species, CDRs.",
    executor=execute_anarci_number,
    troubleshooting_notes=(
        "- A result with is_antibody=False and is_tcr=False is a legitimate finding (the input isn't an "
        "antibody or TCR variable domain) — do not treat it as a tool failure and do not retry.\n"
        "- The `species` field can be unreliable; don't over-index on it when deciding whether numbering worked.\n"
        "- sequence_quality='INCOMPLETE' means the chain is truncated at one end — that is also a valid "
        "finding, not something to fix by retrying this tool (restoration is a different tool)."
    ),
)


def execute_anarci_number_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_anarci_number: an SDK agent runs ANARCI
    numbering and reports the outcome, distinguishing a real tool failure
    from a legitimate "not an antibody" finding."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
