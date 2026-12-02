"""One description of AbAI's tools, for every front end that exposes them.

`claude_agent.py` holds the tool backends as `execute_<name>` functions. They
are ordinary Python: they take keyword arguments of simple types and return a
dict with a `success` key. That is all any caller needs, so rather than
restating each signature by hand in a CLI and again in an MCP server -- two
lists that would drift apart on the first new parameter -- this module reads
the signatures from the functions themselves.

Adding a tool to `claude_agent.py` therefore adds it to the CLI and to the MCP
server with no further work, and changing a parameter changes it in both.

Nothing here imports anything from Anthropic, and nothing here is specific to
an agent: it is the plain-Python description of what AbAI can do.
"""

from __future__ import annotations

import importlib
import inspect
import json
import typing

#: Backends that exist for an agent's benefit rather than as antibody tools.
#: `python` runs arbitrary code, `think` is a reflection scratchpad, and the
#: `memory_*` pair is per-session state. A CLI user has a shell, a notebook
#: and files for all three, and exposing `python` over MCP would hand any
#: connected client arbitrary code execution.
INTERNAL = {"python", "think", "memory_store", "memory_recall",
            "memory_list", "memory_compare"}

_SCALARS = {"str": "string", "int": "integer", "float": "number",
            "bool": "boolean", "list": "array", "dict": "object"}


class Param(typing.NamedTuple):
    name: str
    type: str          # one of _SCALARS' values
    required: bool
    default: object    # None when there is no usable default

    @property
    def flag(self) -> str:
        return "--" + self.name.replace("_", "-")


class Tool(typing.NamedTuple):
    name: str
    func: object
    summary: str        # the first line, for a listing
    description: str    # the whole docstring, for a client choosing a tool
    params: tuple

    @property
    def schema(self) -> dict:
        """A JSON Schema for this tool's arguments, as MCP's tools/list wants."""
        props, required = {}, []
        for p in self.params:
            entry = {"type": p.type}
            if p.type == "array":
                # The backends take lists of positions, of sequences, or of
                # {name, heavy, light} dicts; the element type is not in the
                # signature, so leave it open rather than guess wrong.
                entry["items"] = {}
            if p.default is not None:
                entry["description"] = f"default: {p.default!r}"
            props[p.name] = entry
            if p.required:
                required.append(p.name)
        return {"type": "object", "properties": props, "required": required}


def _annotation_name(param, default) -> str:
    """The JSON type for one parameter, from its annotation or its default."""
    ann = param.annotation
    if ann is not inspect.Parameter.empty:
        name = getattr(ann, "__name__", None) or str(ann)
        if name in _SCALARS:
            return _SCALARS[name]
    # run_lichen's `heavy` and run_space2's `length_tolerance` carry no
    # annotation, so fall back to the default's type, then to a string.
    if isinstance(default, bool):
        return "boolean"
    for py, js in ((int, "integer"), (float, "number"),
                   (list, "array"), (dict, "object"), (str, "string")):
        if isinstance(default, py):
            return js
    return "string"


def _usable_default(value):
    """A default worth showing, or None.

    `run_kasearch` defaults two parameters to a private sentinel that means
    "resolve it from the config": that is not a value a caller can retype, so
    it is reported as having no default and simply left unset.
    """
    if value is inspect.Parameter.empty or value is None:
        return None
    if isinstance(value, (str, int, float, bool, list, dict)):
        return value
    return None


def discover(module_name: str = "claude_agent") -> dict:
    """Read the tools out of the backend module. Returns {name: Tool}."""
    module = importlib.import_module(module_name)
    tools = {}
    for attr in sorted(dir(module)):
        if not attr.startswith("execute_"):
            continue
        name = attr[len("execute_"):]
        if name in INTERNAL:
            continue
        func = getattr(module, attr)
        if not callable(func):
            continue
        params = []
        for p in inspect.signature(func).parameters.values():
            if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
                continue
            default = _usable_default(p.default)
            required = p.default is inspect.Parameter.empty
            params.append(Param(p.name, _annotation_name(p, default),
                                required, default))
        # The whole docstring, not just its first line. The backends document
        # the things that stop a caller getting a wrong answer -- that the
        # tiny OAS tier holds human heavy chains only, so `species` is inert
        # against it and `chain="Light"` fails outright; that ANARCI's species
        # is an indication rather than a finding. A client choosing between
        # tools needs that, and a one-line summary throws all of it away.
        doc = (inspect.getdoc(func) or "").strip()
        summary = doc.split("\n", 1)[0].strip() or f"Run {name}."
        tools[name] = Tool(name, func, summary, doc or summary, tuple(params))
    return tools


def coerce(param: Param, raw: str):
    """Turn one command-line string into the type the backend expects."""
    if param.type == "array":
        text = raw.strip()
        if text.startswith("["):
            return json.loads(text)
        # A bare list is far more common from a shell than JSON: positions as
        # "5,9,12", sequences as "QVQ...,DIQ...".
        return [item.strip() for item in text.split(",") if item.strip()]
    if param.type == "object":
        return json.loads(raw)
    if param.type == "integer":
        return int(raw)
    if param.type == "number":
        return float(raw)
    if param.type == "boolean":
        lowered = raw.strip().lower()
        if lowered in ("1", "true", "yes", "on"):
            return True
        if lowered in ("0", "false", "no", "off"):
            return False
        raise ValueError(f"{param.flag}: expected true or false, got {raw!r}")
    return raw


def invoke(tool: Tool, arguments: dict) -> dict:
    """Call a tool and always return a dict, so a caller never sees a traceback.

    A backend that raises is a bug, not a user error, but a front end that
    dies on it is worse than one that reports it: the CLI's exit code and
    MCP's isError both need a result either way.
    """
    unknown = set(arguments) - {p.name for p in tool.params}
    if unknown:
        return {"success": False,
                "error": f"{tool.name}: unknown argument(s): "
                         f"{', '.join(sorted(unknown))}"}
    missing = [p.name for p in tool.params
               if p.required and p.name not in arguments]
    if missing:
        return {"success": False,
                "error": f"{tool.name}: missing required argument(s): "
                         f"{', '.join(missing)}"}
    try:
        result = tool.func(**arguments)
    except Exception as exc:               # noqa: BLE001 - reported, not raised
        return {"success": False,
                "error": f"{type(exc).__name__}: {exc}"}
    if not isinstance(result, dict):
        return {"success": True, "result": result}
    return result
