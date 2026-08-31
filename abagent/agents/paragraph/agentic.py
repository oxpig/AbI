"""Agentic (SDK-backed) troubleshooting wrapper around execute_run_paragraph."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_run_paragraph

_SPEC = AgenticToolSpec(
    tool_name="run_paragraph",
    tool_description="Predict paratope (antigen-binding) residues from an antibody structure with Paragraph (EGNN model).",
    executor=execute_run_paragraph,
    troubleshooting_notes=(
        "- heavy_chain / light_chain must match the actual chain IDs used in the PDB file — a "
        "dataloader or 'chain not found'-style error usually means those don't match, not that the "
        "model is broken.\n"
        "- 'model weights not found' is an environment/setup problem, not fixable by adjusting "
        "parameters.\n"
        "- binding_residues_count near 0 on a well-formed antibody PDB is unusual and worth flagging in "
        "your summary, but is not itself grounds to retry the identical call."
    ),
)


def execute_run_paragraph_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_run_paragraph."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
