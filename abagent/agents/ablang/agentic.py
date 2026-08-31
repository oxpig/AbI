"""Agentic (SDK-backed) troubleshooting wrapper around execute_ablang_restore."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_ablang_restore

_SPEC = AgenticToolSpec(
    tool_name="ablang_restore",
    tool_description="Restore missing/masked residues (or predict alternatives) with AbLang — single-chain, germline-focused.",
    executor=execute_ablang_restore,
    troubleshooting_notes=(
        "- chain_type must be exactly 'heavy' or 'light' (case-insensitive); any other value is a "
        "caller input error, not a tool bug.\n"
        "- A CUDA out-of-memory error on a contended GPU can be worked around by retrying with "
        "device='cpu' — the chain model is small (~343 MB) and CPU inference is fine here.\n"
        "- A present but empty residue_likelihoods list with a likelihood_error field means restoration "
        "itself still succeeded; only the optional per-position likelihoods failed to compute — report "
        "both facts rather than treating the whole call as failed."
    ),
)


def execute_ablang_restore_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_ablang_restore."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
