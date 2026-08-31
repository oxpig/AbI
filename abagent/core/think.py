"""Structured thinking-pause logging — not a science tool, just traceability."""


def execute_think(what_i_did: str = None, what_i_learned: str = None,
                  problem_or_uncertainty: str = None, options: list = None,
                  decision: str = None, next_checkpoint: str = None) -> dict:
    """Record a thinking/planning pause. Returns the thought for logging."""
    thought = {
        "success": True,
        "message": "Thought recorded. Continue with your decision.",
        "thought": {
            "what_i_did": what_i_did,
            "what_i_learned": what_i_learned,
            "problem_or_uncertainty": problem_or_uncertainty,
            "options": options,
            "decision": decision,
            "next_checkpoint": next_checkpoint
        }
    }
    # Filter out None values
    thought["thought"] = {k: v for k, v in thought["thought"].items() if v is not None}
    return thought
