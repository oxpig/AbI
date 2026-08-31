"""Agentic (SDK-backed) troubleshooting wrappers around the liabilities tools."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_check_liabilities, execute_suggest_liability_fixes

_CHECK_SPEC = AgenticToolSpec(
    tool_name="check_liabilities",
    tool_description="Scan an antibody sequence for manufacturing liability motifs (deamidation, oxidation, glycosylation, etc.).",
    executor=execute_check_liabilities,
    troubleshooting_notes=(
        "- This tool numbers the sequence with ANARCI first; a failure almost always means ANARCI could "
        "not number the input (not an antibody, or badly truncated) — report that plainly rather than "
        "retrying the same call.\n"
        "- total_liabilities=0 is a legitimate clean result, not a sign the scan didn't run."
    ),
)

_SUGGEST_SPEC = AgenticToolSpec(
    tool_name="suggest_liability_fixes",
    tool_description="Identify liabilities and suggest safe amino-acid substitutions with IMGT positions.",
    executor=execute_suggest_liability_fixes,
    troubleshooting_notes=(
        "- Same ANARCI-numbering dependency as check_liabilities: a failure here usually means the input "
        "didn't number, not that this tool is broken.\n"
        "- A liability with no standard safe fix ('risk': 'requires expert review') is an expected, valid "
        "output for some motifs — don't treat it as an error."
    ),
)


def execute_check_liabilities_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_check_liabilities."""
    return run_agentic_tool(_CHECK_SPEC, task or default_task_prompt(_CHECK_SPEC, kwargs))


def execute_suggest_liability_fixes_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_suggest_liability_fixes."""
    return run_agentic_tool(_SUGGEST_SPEC, task or default_task_prompt(_SUGGEST_SPEC, kwargs))
