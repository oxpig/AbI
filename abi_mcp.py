"""Serve AbI's antibody tools over MCP, so any MCP client can call them.

    python -m abi_mcp                 # from the repository
    python /path/to/AbI/abi_mcp.py   # from anywhere

MCP (the Model Context Protocol) is an open protocol, so a client that speaks
it gets these tools whatever model is behind it. Register this server with the
client the way that client documents, for example:

    claude mcp add abi -- /path/to/AbI/.venv/bin/python /path/to/AbI/abi_mcp.py

Give a client the FILE path rather than `-m abi_mcp`: a client launches the
server from its own working directory, where the module would not be found.
Both paths must be absolute, and the interpreter must be the one
`abi_setup.py` built -- the tools live in that environment, not on PATH.

A client's working directory is also where the tools write their models and
TAP directories, so set one if the client allows it.

The tools, their parameters and their JSON schemas come from the `execute_*`
functions in `claude_agent.py` by way of `abi_tools`, so this server never
has to be updated when a tool gains a parameter.

Two implementation notes, both deliberate:

* The protocol is implemented here directly rather than through the `mcp`
  package. The stdio transport is newline-delimited JSON-RPC and the handful
  of methods a tool-and-resource server needs are short, so writing them
  costs less than a new dependency would: the environment is already large, it is pinned by a
  lock file, and a tool server that works today should not stop working
  because a client library moved on.

* Everything a tool prints is sent to stderr while it runs. On this transport
  stdout carries protocol messages only, and a single stray `print` in a
  backend would otherwise corrupt the stream and drop the client.
"""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path

import abi_config
import abi_tools

#: The protocol revision this server is written against. A client that asks
#: for a different one is answered with its own, since the methods used here
#: have been stable across revisions; a client that cannot work with that
#: tells us by closing the connection.
PROTOCOL_VERSION = "2025-06-18"

HERE = Path(__file__).resolve().parent

#: Documents a client can read, as MCP resources. A tool description says what
#: one tool does; these say how the tools relate -- what a GPU costs in VRAM
#: and minutes, which tool to prefer over which, and the principles the
#: optimization pipeline follows. The skills load this for Claude Code, and
#: without it here a client on another model has the instruments and none of
#: the operating knowledge.
RESOURCES = {
    "abi://reference": {
        "path": "abi_reference.md",
        "name": "abi_reference",
        "title": "AbI tool reference",
        "description": ("The call convention, the Core Principles, and the "
                        "optimization spine. Read this before planning a "
                        "multi-tool antibody task."),
        "mimeType": "text/markdown",
    },
    "abi://signatures": {
        "path": "abi_signatures.md",
        "name": "abi_signatures",
        "title": "AbI tool signatures",
        "description": ("Every tool's arguments, returns, VRAM and runtime, "
                        "with its usage notes. Read it before the first tool "
                        "call, once the plan names the tools; it is long, and "
                        "planning does not need it."),
        "mimeType": "text/markdown",
    },
}


def _version() -> str:
    """AbI's version, from the plugin manifest, so there is one source of it."""
    manifest = Path(__file__).resolve().parent / ".claude-plugin" / "plugin.json"
    try:
        return json.loads(manifest.read_text()).get("version", "unknown")
    except (OSError, ValueError):
        return "unknown"


class Server:
    def __init__(self, tools: dict):
        self.tools = tools

    # -- protocol methods ---------------------------------------------------

    def initialize(self, params: dict) -> dict:
        return {
            "protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "abi", "version": _version()},
            "instructions": (
                "OPIG antibody engineering tools: numbering, humanness, "
                "developability (TAP), liabilities, structure prediction, "
                "paratope, flexibility, generation and OAS search. Each tool "
                "returns an object with a boolean `success`; on failure, "
                "`error` says why. Tools write their artefacts (models, TAP "
                "directories) into the server's working directory. "
                "Read the `abi://reference` resource before planning a task "
                "that uses several tools: it carries their VRAM and runtime "
                "costs, which to prefer over which, and the principles the "
                "optimization pipeline follows."
            ),
        }

    def tools_list(self, params: dict) -> dict:
        return {"tools": [{"name": tool.name,
                           "description": tool.description,
                           "inputSchema": tool.schema}
                          for tool in self.tools.values()]}

    def resources_list(self, params: dict) -> dict:
        # Only what is actually on disk: a listing that promises a document
        # the install does not have is worse than a short listing.
        return {"resources": [
            {"uri": uri, "name": spec["name"], "title": spec["title"],
             "description": spec["description"], "mimeType": spec["mimeType"]}
            for uri, spec in RESOURCES.items()
            if (HERE / spec["path"]).is_file()]}

    def resource_templates_list(self, params: dict) -> dict:
        # Nothing parameterised here, but clients ask, and an empty list is a
        # clearer answer than "method not found".
        return {"resourceTemplates": []}

    def resources_read(self, params: dict) -> dict:
        uri = params.get("uri")
        spec = RESOURCES.get(uri)
        if spec is None:
            raise ValueError(f"no such resource: {uri!r}. "
                             f"Available: {', '.join(RESOURCES)}")
        path = HERE / spec["path"]
        if not path.is_file():
            raise ValueError(f"{uri} is not in this install ({spec['path']} "
                             "is missing)")
        return {"contents": [{"uri": uri, "mimeType": spec["mimeType"],
                              "text": path.read_text()}]}

    def tools_call(self, params: dict) -> dict:
        name = params.get("name")
        tool = self.tools.get(name)
        if tool is None:
            return self._content({"success": False,
                                  "error": f"no such tool: {name!r}"},
                                 is_error=True)
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return self._content({"success": False,
                                  "error": "arguments must be an object"},
                                 is_error=True)
        # A backend that prints would otherwise write into the JSON-RPC stream.
        # redirect_stdout catches Python prints; stdout_to_stderr moves file
        # descriptor 1 itself, which catches child processes too -- AbLang's
        # `tar -zxvf` during a first-use weight download, reached even from
        # inside LICHEN, printed its file list straight into the protocol.
        with abi_config.stdout_to_stderr(), \
                contextlib.redirect_stdout(sys.stderr):
            result = abi_tools.invoke(tool, arguments)
        return self._content(result, is_error=not result.get("success"))

    @staticmethod
    def _content(result: dict, is_error: bool = False) -> dict:
        return {
            "content": [{"type": "text",
                         "text": json.dumps(result, indent=2, default=str)}],
            "isError": bool(is_error),
        }

    # -- dispatch -----------------------------------------------------------

    METHODS = {
        "initialize": "initialize",
        "tools/list": "tools_list",
        "tools/call": "tools_call",
        "resources/list": "resources_list",
        "resources/templates/list": "resource_templates_list",
        "resources/read": "resources_read",
        "ping": None,
    }

    def handle(self, message: dict):
        """Answer one message, or return None for a notification."""
        method = message.get("method")
        message_id = message.get("id")

        if message_id is None:
            return None                      # a notification expects no reply

        if method not in self.METHODS:
            return {"jsonrpc": "2.0", "id": message_id,
                    "error": {"code": -32601,
                              "message": f"method not found: {method}"}}

        attribute = self.METHODS[method]
        if attribute is None:                # ping
            return {"jsonrpc": "2.0", "id": message_id, "result": {}}
        try:
            result = getattr(self, attribute)(message.get("params") or {})
        except ValueError as exc:
            # Raised deliberately for a bad parameter -- an unknown resource
            # URI, say. The message is written for the client, so it goes
            # through unprefixed, under the code that says whose fault it is.
            return {"jsonrpc": "2.0", "id": message_id,
                    "error": {"code": -32602, "message": str(exc)}}
        except Exception as exc:             # noqa: BLE001 - reported, not raised
            return {"jsonrpc": "2.0", "id": message_id,
                    "error": {"code": -32603,
                              "message": f"{type(exc).__name__}: {exc}"}}
        return {"jsonrpc": "2.0", "id": message_id, "result": result}


def serve(stdin=None, stdout=None, tools=None) -> int:
    server = Server(tools if tools is not None else abi_tools.discover())
    source = stdin or sys.stdin
    sink = stdout or sys.stdout
    for line in source:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            # Not addressed to any request, so the only honest reply is a
            # parse error with a null id, which the spec allows.
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32700, "message": "parse error"}}
        else:
            response = server.handle(message)
        if response is not None:
            sink.write(json.dumps(response) + "\n")
            sink.flush()
    return 0


if __name__ == "__main__":
    sys.exit(serve())
