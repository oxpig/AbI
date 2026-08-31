"""Generic machinery for wrapping a deterministic execute_<tool> function as
a Claude Agent SDK agent capable of autonomous troubleshooting on top of it.

Each agents/<tool>/agentic.py defines one AgenticToolSpec for its own
execute_<tool> function (plus that tool's known failure modes) and calls
run_agentic_tool() here. The SDK's own multi-turn tool-use loop is what does
the actual troubleshooting: the agent calls the wrapped tool, sees the error
text, reasons about it, and retries with adjusted parameters — no retry loop
is hand-written here.

This is a PARALLEL entry point, not a replacement: `execute_<tool>()` stays
the plain, instant, deterministic function; `execute_<tool>_agentic()` is an
opt-in path for callers that specifically want autonomous troubleshooting and
are willing to pay the LLM round-trip cost/latency for it.

Requires the `claude-agent-sdk` package and a `claude` CLI on PATH with
credentials available to it (the same CLI the abagent.def container already
installs for running ABagent itself) — see README.md.
"""

from __future__ import annotations

import asyncio
import inspect
import json
from dataclasses import dataclass
from types import ModuleType
from typing import Any, Callable

# claude_agent_sdk is imported lazily (see _sdk()) so that importing this
# module — and therefore importing any agents/<tool>/__init__.py, and
# therefore `claude_agent.py` itself — never requires the SDK to be
# installed. Only actually calling run_agentic_tool() does. This keeps every
# plain execute_<tool>() call working with zero new dependencies.
_sdk_module: ModuleType | None = None


def _sdk() -> ModuleType:
    global _sdk_module
    if _sdk_module is None:
        try:
            import claude_agent_sdk
        except ImportError as exc:
            raise ImportError(
                "The agentic tool wrappers need the 'claude-agent-sdk' package "
                "(pip install claude-agent-sdk) plus a `claude` CLI on PATH — "
                "see README.md's 'Agentic tool wrappers' section. Plain "
                "execute_<tool>() calls don't need any of this."
            ) from exc
        _sdk_module = claude_agent_sdk
    return _sdk_module


# Matches CLAUDE.md's own operator convention: cheap model for narrow,
# well-specified tool-execution-and-troubleshooting tasks. Override per-spec
# for a tool whose failure modes need heavier reasoning.
DEFAULT_MODEL = "claude-haiku-4-5"
DEFAULT_MAX_TURNS = 6
DEFAULT_MAX_BUDGET_USD = 0.50

_JSON_SCHEMA_TYPES = (str, int, float, bool, list, dict)


def _infer_input_schema(fn: Callable) -> dict[str, Any]:
    """Build the SDK's {param_name: type} schema from a function's own
    type hints, falling back to str for unannotated / exotic params."""
    schema = {}
    for name, param in inspect.signature(fn).parameters.items():
        ann = param.annotation
        schema[name] = ann if ann in _JSON_SCHEMA_TYPES else str
    return schema


@dataclass
class AgenticToolSpec:
    """Describes one execute_<tool> function as an SDK-agent-callable tool."""

    tool_name: str  # becomes mcp__<tool_name>__<tool_name>
    tool_description: str
    executor: Callable[..., dict]  # the existing execute_<tool> function (sync, returns a dict)
    troubleshooting_notes: str = ""  # known gotchas, from lessons.json / abagent_reference.md
    input_schema: dict[str, Any] | None = None  # None -> inferred from executor's signature
    model: str = DEFAULT_MODEL
    max_turns: int = DEFAULT_MAX_TURNS
    max_budget_usd: float | None = DEFAULT_MAX_BUDGET_USD
    allow_bash: bool = False  # let the agent shell out (read-only) to inspect logs/containers

    def resolved_schema(self) -> dict[str, Any]:
        return self.input_schema if self.input_schema is not None else _infer_input_schema(self.executor)


def default_task_prompt(spec: AgenticToolSpec, kwargs: dict[str, Any]) -> str:
    provided = {k: v for k, v in kwargs.items() if v is not None}
    return (
        f"Call the `{spec.tool_name}` tool with these parameters: {provided!r}. "
        f"If it fails, troubleshoot and retry as instructed in your system prompt, "
        f"then report the final outcome."
    )


def _make_sdk_tool(spec: AgenticToolSpec):
    async def handler(args: dict[str, Any]) -> dict[str, Any]:
        try:
            result = spec.executor(**args)
        except Exception as exc:  # the executor never raises by its own contract, but don't trust that blindly
            return {
                "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                "is_error": True,
            }
        return {
            "content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}],
            "is_error": not bool(result.get("success")) if isinstance(result, dict) else False,
        }

    handler.__name__ = f"{spec.tool_name}_handler"
    return _sdk().tool(spec.tool_name, spec.tool_description, spec.resolved_schema())(handler)


def _bash_permission(tool_name, input_data, context):
    csdk = _sdk()
    if tool_name != "Bash":
        return csdk.PermissionResultDeny(message=f"{tool_name} not permitted in a tool-troubleshooting agent")
    command = input_data.get("command", "")
    DENY = ("rm ", "mv ", ">", "kill", "sudo", "chmod", "mkfs", "dd if=")
    if any(d in command for d in DENY):
        return csdk.PermissionResultDeny(message="Only read-only diagnostic commands are permitted here")
    return csdk.PermissionResultAllow()


def _build_system_prompt(spec: AgenticToolSpec) -> str:
    parts = [
        f"You run exactly one tool, `{spec.tool_name}` ({spec.tool_description}), on behalf of an "
        "antibody-engineering pipeline. You are a troubleshooting specialist for this one tool only — "
        "you are not a general antibody-engineering assistant and should not reason beyond this tool's scope.",
        "Call the tool with the parameters you are given. If it fails, read the error text carefully, "
        "form a specific hypothesis about the cause, and retry with adjusted parameters — never retry "
        "the exact same call twice. Make at most a few attempts, then stop and report plainly what you "
        "tried, what happened, and whether it ultimately succeeded. Never fabricate a result the tool "
        "did not actually return, and never claim success the tool result did not report.",
    ]
    if spec.troubleshooting_notes:
        parts.append("Known gotchas for this tool:\n" + spec.troubleshooting_notes)
    return "\n\n".join(parts)


async def _run_agentic_async(spec: AgenticToolSpec, task_prompt: str) -> dict[str, Any]:
    csdk = _sdk()
    server = csdk.create_sdk_mcp_server(name=spec.tool_name, tools=[_make_sdk_tool(spec)])
    allowed_tools = [f"mcp__{spec.tool_name}__{spec.tool_name}"]

    options_kwargs = dict(
        mcp_servers={spec.tool_name: server},
        allowed_tools=allowed_tools,
        system_prompt=_build_system_prompt(spec),
        model=spec.model,
        max_turns=spec.max_turns,
        permission_mode="default",
    )
    if spec.max_budget_usd is not None:
        options_kwargs["max_budget_usd"] = spec.max_budget_usd
    if spec.allow_bash:
        options_kwargs["allowed_tools"] = allowed_tools + ["Bash"]
        options_kwargs["can_use_tool"] = _bash_permission

    options = csdk.ClaudeAgentOptions(**options_kwargs)

    attempts: list[dict[str, Any]] = []
    primary_result = None
    summary = None
    cost_usd = None
    num_turns = None
    agent_reported_ok = False

    pending_calls: dict[str, Any] = {}
    async for message in csdk.query(prompt=task_prompt, options=options):
        if isinstance(message, csdk.AssistantMessage):
            for block in message.content:
                if isinstance(block, csdk.ToolUseBlock):
                    pending_calls[block.id] = block.input
        elif isinstance(message, csdk.UserMessage):
            content = message.content if isinstance(message.content, list) else []
            for block in content:
                if isinstance(block, csdk.ToolResultBlock):
                    call_input = pending_calls.pop(block.tool_use_id, None)
                    raw = block.content
                    text = raw if isinstance(raw, str) else json.dumps(raw, default=str)
                    attempts.append({"input": call_input, "is_error": block.is_error, "output": text})
                    if not block.is_error:
                        try:
                            parsed = json.loads(text)
                        except (TypeError, ValueError):
                            parsed = None
                        if isinstance(parsed, dict) and parsed.get("success"):
                            primary_result = parsed
        elif isinstance(message, csdk.ResultMessage):
            agent_reported_ok = not message.is_error
            summary = message.result
            cost_usd = message.total_cost_usd
            num_turns = message.num_turns

    return {
        "success": agent_reported_ok and primary_result is not None,
        "primary_result": primary_result,
        "attempts": attempts,
        "summary": summary,
        "cost_usd": cost_usd,
        "num_turns": num_turns,
    }


def run_agentic_tool(spec: AgenticToolSpec, task_prompt: str) -> dict[str, Any]:
    """Synchronous entry point — what each execute_<tool>_agentic() calls."""
    return asyncio.run(_run_agentic_async(spec, task_prompt))
