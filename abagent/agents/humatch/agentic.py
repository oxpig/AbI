"""Agentic (SDK-backed) troubleshooting wrappers around the Humatch tools."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_humatch_classify, execute_humatch_humanise

_CLASSIFY_SPEC = AgenticToolSpec(
    tool_name="humatch_classify",
    tool_description="Score humanness (CNN_H/CNN_L/CNN_P) with Humatch, single pair or batch CSV.",
    executor=execute_humatch_classify,
    troubleshooting_notes=(
        "- Batch mode needs heavy_col/light_col to match the CSV's actual column names — a parse failure "
        "on batch output usually means those don't match; check the CSV header before retrying.\n"
        "- A timeout on a large CSV is a real timeout, not a hang — suggest retrying with a smaller CSV "
        "split rather than the identical call.\n"
        "- 'Could not parse scores from output' with raw_output present means the CLI ran but its stdout "
        "format didn't match what was expected — report the raw_output rather than guessing at a fix."
    ),
)

_HUMANISE_SPEC = AgenticToolSpec(
    tool_name="humatch_humanise",
    tool_description="Humanize heavy/light chains with Humatch, optionally targeting a specific V-gene family.",
    executor=execute_humatch_humanise,
    troubleshooting_notes=(
        "- Humatch-humanise can spuriously add an extra Cys at the FW4 C-terminus. After a successful "
        "humanization, note in your summary that the caller should audit for exactly 2 Cys per chain — "
        "this tool does not check that itself.\n"
        "- target_gene_H / target_gene_L must be valid family codes (e.g. 'hv1','hv3','hv4','kv1','kv3',"
        "'lv1','lv3'); an unrecognized code is a caller input error, not a tool bug — report it rather "
        "than silently dropping the constraint.\n"
        "- Batch runs have no fixed timeout and can legitimately take a long time on a large CSV; a slow "
        "batch is not evidence of a hang unless it errors out."
    ),
)


def execute_humatch_classify_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_humatch_classify."""
    return run_agentic_tool(_CLASSIFY_SPEC, task or default_task_prompt(_CLASSIFY_SPEC, kwargs))


def execute_humatch_humanise_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_humatch_humanise."""
    return run_agentic_tool(_HUMANISE_SPEC, task or default_task_prompt(_HUMANISE_SPEC, kwargs))
