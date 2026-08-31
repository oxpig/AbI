"""Agentic (SDK-backed) troubleshooting wrapper around execute_run_humab."""

from abagent.core.agentic import AgenticToolSpec, default_task_prompt, run_agentic_tool

from .tool import execute_run_humab

_SPEC = AgenticToolSpec(
    tool_name="run_humab",
    tool_description="Hu-mAb humanness scoring (score_only=True) or full iterative humanisation (score_only=False), run inside the SAbBox Singularity container.",
    executor=execute_run_humab,
    troubleshooting_notes=(
        "- 'Hu-mAb models directory not found' or 'RF models missing' is an environment/setup problem "
        "(the on-disk .pkl models aren't in place) — this cannot be fixed by adjusting parameters and "
        "retrying; report it clearly as an environment issue.\n"
        "- score_only=False (full humanisation) can legitimately take up to ~30 minutes on a heavily "
        "non-human input — a slow run is not itself a failure; only treat an actual timeout error or "
        "non-zero exit as one.\n"
        "- The light-chain kappa/lambda family is decided from ANARCI internally, not from Hu-mAb's own "
        "(unreliable) classifier — you do not need to pass or guess vgene_l unless you want to force a "
        "specific V-gene family.\n"
        "- 'Singularity not available' / image-not-found errors are environment problems, not something "
        "to retry with different heavy/light arguments."
    ),
)


def execute_run_humab_agentic(task: str = None, **kwargs) -> dict:
    """Agentic version of execute_run_humab."""
    return run_agentic_tool(_SPEC, task or default_task_prompt(_SPEC, kwargs))
