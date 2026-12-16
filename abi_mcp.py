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
import io
import hashlib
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


#: The MIME type an MCP Apps host looks for. A resource served under anything
#: else is a document the client may show as text; under this one it is a page
#: the host renders in a panel beside the conversation.
UI_MIME = "text/html;profile=mcp-app"

#: The MCP Apps extension a host declares in `initialize` when it can render
#: those pages. We record what the client said so a tool can report it: on a
#: host without the extension the panel tools are still callable and simply
#: return their text summary.
UI_EXTENSION = "io.modelcontextprotocol/ui"

def _ui_uri(path: str, stem: str) -> str:
    """A `ui://` URI that changes when the page does.

    The host caches a panel page against its URI: editing the HTML and calling
    the tool again re-renders the version the host already has, which cost an
    hour the first time it happened. Hashing the file into the URI means a
    changed page is a different resource, so an updated AbI never leaves a
    user looking at the panel that shipped with the version before.
    """
    file = HERE / path
    if not file.is_file():
        return f"ui://abi/{stem}.html"
    digest = hashlib.sha256(file.read_bytes()).hexdigest()[:16]
    return f"ui://abi/{stem}-{digest}.html"


HELLO_URI = _ui_uri("abi_panel/hello.html", "hello")

#: What `show_results` declares. Each call then names its own page on the
#: result; this one stands in for a session where no run has been opened.
RESULTS_URI = _ui_uri("abi_panel/results.html", "results")

#: The panel pages, as `ui://` resources. One for now -- the Part 1 spike.
UI_RESOURCES = {
    RESULTS_URI: {
        "path": "abi_panel/results.html",
        "name": "abi_panel_results",
        "title": "AbI results panel",
        "description": "The candidate panel, as served before a run is "
                       "opened in it.",
    },
    HELLO_URI: {
        "path": "abi_panel/hello.html",
        "name": "abi_panel_hello",
        "title": "AbI panel (hello)",
        "description": "A one-card page that proves the panel renders and "
                       "says which parts of the host bridge work.",
    },
}


def _panel_probe(_params: dict) -> dict:
    """A tiny resource the page reads, to prove `resources/read` reaches here."""
    return {"mimeType": "application/json",
            "text": json.dumps({"from": "abi_mcp", "version": _version()})}


def _panel_data_probe(_params: dict) -> dict:
    """The same JSON, under a `ui://` URI instead of an `abi://` one.

    Claude reads the panel page's own `ui://` resource for the page and
    refuses `abi://` outright, so the question for Part 3 is whether the
    scheme is all that matters, or whether only the one resource named in the
    tool's `_meta` may be read. This is a `ui://` URI that is not a page.
    """
    return {"mimeType": "application/json",
            "text": json.dumps({"from": "abi_mcp", "scheme": "ui"})}


def _panel_bulk_probe(_params: dict) -> dict:
    """About the size of a real Fv's PDB, to find the ceiling on a read."""
    return {"mimeType": "text/plain", "text": "ATOM" * (128 * 1024)}


def _as_page(payload: str) -> dict:
    """Data dressed as a panel page, which is the one thing a read allows.

    A `ui://` resource that is not a page is refused whatever its size or
    type, so either the host passes only `text/html;profile=mcp-app` through,
    or it passes only the page the tool declares. The difference decides
    whether a structure can be fetched when the user opens it or has to be
    built into the panel up front, and these two resources separate them.
    """
    return {"mimeType": UI_MIME,
            "text": "<!doctype html><title>AbI data</title>"
                    f'<script type="application/json" id="d">{payload}</script>'}


def _panel_page_small(_params: dict) -> dict:
    return _as_page(json.dumps({"from": "abi_mcp", "shape": "page"}))


def _panel_page_bulk(_params: dict) -> dict:
    return _as_page(json.dumps({"filler": "ATOM" * (128 * 1024)}))


#: Resources that are generated rather than read off disk.
DYNAMIC_RESOURCES = {
    "ui://abi/probe-data.json": {
        "name": "abi_panel_data_probe",
        "title": "AbI panel data probe",
        "description": "Small JSON under a ui:// URI, read by the panel page.",
        "mimeType": "application/json",
        "build": _panel_data_probe,
    },
    "ui://abi/probe-bulk.txt": {
        "name": "abi_panel_bulk_probe",
        "title": "AbI panel bulk probe",
        "description": "Half a megabyte under a ui:// URI, the size of a "
                       "structure the panel would load.",
        "mimeType": "text/plain",
        "build": _panel_bulk_probe,
    },
    "ui://abi/probe-page-small.html": {
        "name": "abi_panel_page_small",
        "title": "AbI panel data, shaped as a page",
        "description": "A few dozen bytes of JSON inside an MCP Apps page.",
        "mimeType": UI_MIME,
        "build": _panel_page_small,
    },
    "ui://abi/probe-page-bulk.html": {
        "name": "abi_panel_page_bulk",
        "title": "AbI panel bulk data, shaped as a page",
        "description": "Half a megabyte of JSON inside an MCP Apps page, the "
                       "size of a structure the panel would load on demand.",
        "mimeType": UI_MIME,
        "build": _panel_page_bulk,
    },
    "abi://panel/probe.json": {
        "name": "abi_panel_probe_resource",
        "title": "AbI panel probe",
        "description": "A fixed small JSON document, read by the panel page to "
                       "check that resource reads are proxied to this server.",
        "mimeType": "application/json",
        "build": _panel_probe,
    },
}


def _version() -> str:
    """AbI's version, from the plugin manifest, so there is one source of it."""
    manifest = Path(__file__).resolve().parent / ".claude-plugin" / "plugin.json"
    try:
        return json.loads(manifest.read_text()).get("version", "unknown")
    except (OSError, ValueError):
        return "unknown"


def _hello(server, arguments: dict) -> dict:
    """The spike's tool: open the panel and hand it one value."""
    value = arguments.get("value") or "hello from AbI"
    # `page_uri` is here because the page cannot know its own content-hashed
    # URI, and a resource read of itself is the cleanest test of whether the
    # host proxies reads at all. It is a few dozen characters; on this host
    # structuredContent reaches the model, so nothing bulky belongs in it.
    structured = {"value": value, "ui_capability": server.ui_capability,
                  "page_uri": HELLO_URI}
    # Measured, not assumed: Claude puts structuredContent into the model's
    # context and drops the text block, the reverse of what the spec says. 40
    # kB of filler sent this way arrived in the conversation unbroken, so no
    # structure may travel in a tool result. This argument is kept only to
    # re-check the behaviour on another host.
    kilobytes = arguments.get("payload_kb") or 0
    if kilobytes:
        structured["payload"] = "ATOM" * (256 * int(kilobytes))
    return {
        "structuredContent": structured,
        "content": [{"type": "text", "text": json.dumps(
            {"success": True, "value": value,
             "panel": "ui://abi/hello.html",
             # Said in the text result too, because on a client that cannot
             # render the page this is the only place it can be seen.
             "host_declared_mcp_apps": bool(server.ui_capability)},
            indent=2)}],
    }


#: Backend tools whose result also opens a panel. Only where a panel shows
#: what text cannot: TAP's patch map is 3D. A Humatch score or one chain's
#: liabilities reads as well as a short table in the reply, which costs
#: nothing and stays in the conversation, so those have no panel; their
#: builders stay in `abi_panel/tools.py` for a run's viewer to use.
TOOL_PANEL_NAMES = ("run_tap",)


def _panel_page(data: dict) -> str:
    """The panel page with `data` built in, and the 3D viewer if it draws one."""
    viewer = ""
    if any(s["payload"].get("pdb") for s in data.get("structures", [])):
        from abi_report import viewer_js
        viewer = viewer_js()
    return ((HERE / "abi_panel" / "results.html").read_text()
            .replace("/*PANEL_DATA*/", json.dumps(data, separators=(",", ":"),
                                                  default=str)
                     .replace("</", "<\\/"))
            .replace("/*VIEWER_LIBRARY*/", viewer))


def _show_results(server, arguments: dict) -> dict:
    """Open a run's results in the panel.

    The page is built with the run's data already in it and served under a
    URI that hashes that data, because this host lets a page read only its
    own resource -- so a table or a structure cannot be fetched afterwards,
    and a fixed URI would show the first run for the rest of the session.

    The model gets a sentence. Everything else is in the page, which the host
    fetches itself and the conversation never sees.
    """
    from abi_panel import results as panel_results

    cap = arguments.get("max_structures")
    try:
        cap = (panel_results.MAX_STRUCTURES if cap is None
               else max(0, int(cap)))
    except (TypeError, ValueError):
        cap = panel_results.MAX_STRUCTURES
    try:
        payload = panel_results.build(arguments.get("run_dir") or "",
                                      arguments.get("table"),
                                      max_structures=cap)
        # The run's own page carries everything, structures included: it
        # reaches the panel as the resource the tool declares, which the
        # conversation never sees, so it has no context budget to keep.
        full = panel_results.build(
            arguments.get("run_dir") or "", arguments.get("table"),
            max_structures=panel_results.EMBED_MAX_STRUCTURES,
            structure_bytes=panel_results.EMBED_STRUCTURE_BYTES)
        full = panel_results.shape(
            full, views=arguments.get("views"),
            candidates=arguments.get("candidates"),
            focus=arguments.get("focus"), color_by=arguments.get("color_by"),
            display=arguments.get("display"))
        payload = {**panel_results.shape(
            payload, views=arguments.get("views"),
            candidates=arguments.get("candidates"),
            focus=arguments.get("focus"), color_by=arguments.get("color_by"),
            display=arguments.get("display"))}
    except (panel_results.NotAllowed, panel_results.BadView) as exc:
        return {"content": [{"type": "text",
                             "text": json.dumps({"success": False,
                                                 "error": str(exc)}, indent=2)}],
                "isError": True}

    # This host renders only the page a tool declares, as declared when it
    # draws the panel, and lets the page read only that one resource
    # (`abi_panel/HOST_FINDINGS.md`). So the run's page gets its own address,
    # the tool declares it, and the result waits until the host has re-read
    # the tool list. The page reaches the panel with its 3D view and no data
    # passes through the conversation.
    page = _panel_page(full)
    run_uri = server.fill_slot(page)
    server.remember(run_uri, arguments)

    # The same page, on disk. A host that draws the panel needs none of
    # this; one that never reads the resource -- measured, see
    # `abi_panel/HOST_FINDINGS.md` -- leaves the caller with a page nobody
    # can see, and this file is how it still reaches the screen: sent with
    # `display="render"`, it opens beside the conversation. One file per
    # run, overwritten, so a session does not litter the run directory.
    page_file = None
    try:
        written = Path(str(full["run"])) / "panel.html"
        written.write_text(page, encoding="utf-8")
        page_file = str(written)
    except Exception as error:                 # noqa: BLE001 - not fatal
        print(f"abi_mcp: could not write the panel page: {error!r}",
              file=sys.stderr)

    table = json.dumps(payload, separators=(",", ":"), default=str)
    # Counted from the page's copy: that is what the panel shows.
    summary = panel_results.summary(full)
    return {
        "_meta": {"ui": {"resourceUri": run_uri},
                  "abi": {"payload_kb": round(len(table.encode()) / 1024),
                          "page_kb": round(len(page.encode()) / 1024)}},
        # The route that is proven to reach a page on this host -- and the one
        # that lands in the conversation, so it carries the table and the
        # flags and nothing bulky. The structures ride in the text block
        # below, where they cost no context; a host that does not deliver it
        # leaves the panel with everything but the 3D view, and says so.
        # What the conversation sees, and so all that it pays for: the run
        # lives in the page, which reaches the panel as a resource. The table
        # used to ride here as a fallback, at about 19 kB a call; the page now
        # arrives with the run in it on the first draw, so this keeps to
        # what the model needs to talk about the run.
        "structuredContent": {
            "run": payload["run"], "table": payload["table"],
            "candidates": payload["counts"]["candidates"],
            "page": run_uri,
            "summary": summary,
            "panel_shows": full["view"],
            "flagged": panel_results.flagged(full),
            # Send this with `display="render"` to put the run on screen.
            "page_file": page_file,
        },
        "content": [
            {"type": "text", "text": json.dumps(
                {"success": True, "summary": summary,
                 "panel": run_uri,
                 "payload_kb": round(len(table.encode()) / 1024)}, indent=2)},
            # The table itself, for the page. A text block reaches the panel
            # and not the model, which is what keeps a 400 kB run out of the
            # conversation; the panel picks this block out by its shape.
            {"type": "text", "text": table},
        ],
    }


def _probe(server, arguments: dict) -> dict:
    """Called by the page, never by the model: proves the tool bridge works."""
    echo = str(arguments.get("echo") or "")
    return {"structuredContent": {"echo": f"{echo} -> abi_mcp {_version()}"},
            "content": [{"type": "text", "text": f"echo: {echo}"}]}


#: Tools that belong to the panel. `visibility` is the MCP Apps rule for who
#: may call one: `model` puts it in the agent's tool list, `app` lets the page
#: call it over this same connection. The probe is `app` only, which is how
#: Part 3 will load structures without putting them in the conversation.
PANEL_TOOLS = {
    "panel_hello": {
        "description": ("Open the AbI panel (spike). Renders a page beside the "
                        "conversation showing one value passed through from "
                        "this tool's result, and reports which parts of the "
                        "MCP Apps bridge the host provides."),
        "schema": {"type": "object",
                   "properties": {
                       "value": {"type": "string",
                                 "description": "Text for the panel to display."},
                       "payload_kb": {
                           "type": "integer",
                           "description": "Diagnostic: also return this many "
                                          "kB of filler in structuredContent, "
                                          "to see what the host does with "
                                          "bulk data in a tool result."}},
                   "required": []},
        "visibility": ["model", "app"],
        "resourceUri": HELLO_URI,
        "handler": _hello,
    },
    "show_results": {
        "description": (
            "Open an AbI run in the panel beside the conversation, showing "
            "only what the question needs. Views: compare (humanness and "
            "substitutions per candidate), developability (TAP flags with "
            "values), structure (3D, coloured by TAP patches, paratope, CDR-H3 "
            "flexibility or substitutions), mutations (every substitution vs "
            "the parental, with paratope and loop scores), liabilities "
            "(each motif, the IMGT region it falls in, and whether it is in "
            "a CDR), files (every CSV "
            "in the run, sortable and exportable). Omit `views` for the full "
            "viewer. Pick `views`, `candidates` and `focus` from what the "
            "user asked: 'Humatch scores' -> views [compare]; 'show me v26_C' "
            "-> views [structure], focus v26_C; 'why is v26_C amber' -> views "
            "[structure, developability], focus v26_C, color_by patches. A "
            "structure or a full viewer opens full screen; one table stays in "
            "the chat. Returns a short summary; the data is in the panel, "
            "not in this result."),
        "schema": {"type": "object",
                   "properties": {
                       "run_dir": {"type": "string",
                                   "description": (
                                       "The run directory. Any of these: "
                                       "outputs/claude_code/my_run, "
                                       "claude_code/my_run, or the full "
                                       "path. It must be inside AbI's "
                                       "outputs folder.")},
                       "table": {"type": "string",
                                 "description": "Which results table, when "
                                                "the run holds several."},
                       "max_structures": {
                           "type": "integer",
                           "description": (
                               "How many 3D structures to send to the panel "
                               "(default 2, about 100 kB each). 0 sends the "
                               "flags and sequences with no 3D view, which "
                               "is the light version to try when a panel "
                               "comes up empty.")},
                       "views": {
                           "type": "array", "items": {"type": "string"},
                           "description": (
                               "Which views to show, in tab order: compare, "
                               "developability, structure, mutations, "
                               "liabilities, files. Also accepted: "
                               "humanness, humatch, tap, patches, paratope, "
                               "flexibility, 3d, csv, liability, "
                               "substitutions, patch_map. Omit for all.")},
                       "candidates": {
                           "type": "array", "items": {"type": "string"},
                           "description": (
                               "Only these candidates (the parental is kept "
                               "as the reference). Omit for all.")},
                       "focus": {
                           "type": "string",
                           "description": (
                               "Open on one candidate, or one residue of it: "
                               "'v26_C' or 'v26_C:H:112' (chain, IMGT).")},
                       "color_by": {
                           "type": "string",
                           "enum": ["patches", "paratope", "flex", "muts",
                                    "risk"],
                           "description": (
                               "How the structure is coloured. risk needs the "
                               "run's roles.json, written by "
                               "ab-diversity-select.")},
                       "display": {
                           "type": "string", "enum": ["auto", "inline", "fullscreen"],
                           "description": (
                               "auto (default): full screen for a structure "
                               "or three views or more, in the chat otherwise.")}},
                   "required": ["run_dir"]},
        "visibility": ["model", "app"],
        "resourceUri": RESULTS_URI,
        "handler": _show_results,
    },
    "panel_probe": {
        "description": "Echo a string back to the panel page.",
        "schema": {"type": "object",
                   "properties": {"echo": {"type": "string"}},
                   "required": []},
        "visibility": ["app"],
        "handler": _probe,
    },
}

#: The probe page and its two tools measure what this host lets a panel do;
#: they produced `abi_panel/HOST_FINDINGS.md`, and the host will change, so
#: they are kept rather than deleted. They are of no use to anyone running
#: AbI, though, and `panel_hello` is model-visible, so an install would carry
#: a tool nobody should call. Set ABI_PANEL_DEBUG=1 to register them.
PROBE_TOOLS = ("panel_hello", "panel_probe")


def probes_on() -> bool:
    import os
    return os.environ.get("ABI_PANEL_DEBUG", "").strip() not in ("", "0", "false")


if not probes_on():
    for _name in PROBE_TOOLS:
        PANEL_TOOLS.pop(_name, None)
    UI_RESOURCES.pop(HELLO_URI, None)


class HoldRead(Exception):
    """A read of the empty page slot, to answer when a call fills it."""


#: How long a held read waits for a call before it gets the template.
HOLD_WAIT = 20.0

#: The same wait, once this connection has already served a run's page.
#: Measured: after a call the host re-reads the tool list and asks for the
#: slot declared *after* the call, which no call will ever fill. Holding
#: that for 20 s and then answering with the empty template replaced a drawn
#: panel with "no run reached it". So once there is a page to fall back on,
#: the wait is short and the answer is that page.
#: Measured: the host reads the slot before it sends the call, and the gap
#: is not small or steady -- 2 s, 6 s, and 17 s on three consecutive calls,
#: because it widens with however long the model takes between naming the
#: tool and sending it. Answer too early and the panel draws the *previous*
#: run, which reads as a bug in the run rather than a race: the user sees a
#: colouring "not run" that the run in fact carries.
#:
#: The ceiling is the host's own patience: it cancels a `resources/read`
#: exactly 30 seconds in and draws "Couldn't load this widget". A hold
#: longer than that never answers at all, which is worse than answering
#: with the previous run. So: comfortably past the widest gap measured,
#: comfortably inside the host's 30.
HOLD_WAIT_FILLED = 25.0


def _trace(text: str) -> None:
    """One line per message, to ABI_MCP_TRACE when set: the host's order of
    reads and calls cannot be seen any other way."""
    import os, time
    path = os.environ.get("ABI_MCP_TRACE")
    if not path:
        return
    try:
        with open(path, "a") as out:
            out.write(f"{time.strftime('%H:%M:%S')}.{int(time.time()*1000)%1000:03d} {text}\n")
    except OSError:
        pass


class Server:
    def __init__(self, tools: dict):
        self.tools = tools
        #: What the client said about MCP Apps in `initialize`, or None.
        self.ui_capability = None
        #: Pages built for a particular run during this session, by URI.
        self.pages = {}
        #: The page `show_results` declares now: the template until a run is
        #: opened, then the last run's own page. The host draws a panel from
        #: the declaration it holds when it draws, after re-reading the tool
        #: list -- measured: an empty slot declared ahead got the template,
        #: and a run's page declared during the call showed on the redraw.
        #: The token keeps pages from an earlier server process, which the
        #: host may have cached under the same address, from being reused.
        self.slot_token = __import__("secrets").token_hex(4)
        self.slot_count = 0
        #: The empty slot each panel tool declares, by tool name.
        self.slots = {}
        for tool in ("show_results",) + tuple(TOOL_PANEL_NAMES):
            self.slots[tool] = self._slot()
            self.slot_count += 1
        #: Reads of the empty slot, held until a call fills it:
        #: [(request id, uri, deadline)].
        self.held = []
        #: Notifications to send before the next response.
        self.outbox = []

    def _slot(self) -> str:
        return f"ui://abi/run-{self.slot_token}-{self.slot_count}.html"

    #: How many filled slots to keep. A page is a couple of megabytes, and a
    #: host re-reads a panel's page when it is scrolled back into view.
    KEEP_SLOTS = 12

    @property
    def results_uri(self) -> str:
        return self.slots["show_results"]

    @results_uri.setter
    def results_uri(self, uri: str) -> None:
        self.slots["show_results"] = uri

    def fill_slot(self, page: str, tool: str = "show_results") -> str:
        """Fill the slot the tool declared with a run's page; declare the next.

        Measured: the host opens a call's panel, and reads its page, before
        it sends the call. So the page a call shows is the slot declared
        before it, and its read is held (`held`) until this fills it.
        """
        uri = self.slots[tool]
        self.pages[uri] = page
        for old in list(self.pages)[:-self.KEEP_SLOTS]:
            del self.pages[old]
        self.slots[tool] = self._slot()
        self.slot_count += 1
        self.outbox += [
            {"jsonrpc": "2.0", "method": "notifications/tools/list_changed"},
            {"jsonrpc": "2.0", "method": "notifications/resources/list_changed"}]
        return uri

    #: Where each page address's arguments are kept, so a page asked for
    #: after a restart can be built again. The host redraws a conversation's
    #: panels when it reconnects, each asking for the address it was given;
    #: without this every old panel came back as an empty template.
    INDEX_KEEP = 300

    @staticmethod
    def _index_path() -> Path:
        import os
        root = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
        return root / "abi" / "panel_pages.json"

    def _index(self) -> dict:
        try:
            return json.loads(self._index_path().read_text())
        except (OSError, ValueError):
            return {}

    def remember(self, uri: str, arguments: dict) -> None:
        index = self._index()
        index[uri] = arguments
        try:
            path = self._index_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            keep = dict(list(index.items())[-self.INDEX_KEEP:])
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(keep))
            tmp.replace(path)
        except OSError:
            pass                    # a panel that cannot come back later

    def rebuild(self, uri: str) -> str | None:
        """The page at `uri` from an earlier server process, built again."""
        arguments = self._index().get(uri)
        if not isinstance(arguments, dict):
            return None
        if "tool" in arguments:
            # A single tool's panel: its result was kept with the address.
            from abi_panel import tools as tool_panels
            try:
                return _panel_page(tool_panels.build(
                    arguments["tool"], arguments.get("arguments") or {},
                    arguments.get("result") or {}))
            except Exception:                  # noqa: BLE001 - the template then
                return None
        helper = Server({})
        helper.results_uri = uri
        helper.remember = lambda *_: None
        result = _show_results(helper, arguments)
        return None if result.get("isError") else helper.pages.get(uri)

    # -- protocol methods ---------------------------------------------------

    def initialize(self, params: dict) -> dict:
        extensions = ((params.get("capabilities") or {})
                      .get("extensions") or {})
        self.ui_capability = extensions.get(UI_EXTENSION)
        print(f"abi_mcp: client MCP Apps capability: {self.ui_capability!r}",
              file=sys.stderr)
        return {
            "protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
            # listChanged: `show_results` re-declares its page for every run
            # and says so, so a host that renders only the declared page
            # loads the run's own (see `_show_results`).
            "capabilities": {"tools": {"listChanged": True},
                             "resources": {"listChanged": True}},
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
        listing = []
        for tool in self.tools.values():
            entry = {"name": tool.name, "description": tool.description,
                     "inputSchema": tool.schema}
            if tool.name in TOOL_PANEL_NAMES:
                # Its result opens a panel too: the same page, with only the
                # views this tool's output fills (`abi_panel/tools.py`).
                entry["_meta"] = {"ui": {"resourceUri": self.slots[tool.name],
                                         "visibility": ["model", "app"]}}
            listing.append(entry)
        for name, spec in PANEL_TOOLS.items():
            meta = {"ui": {"visibility": list(spec["visibility"])}}
            if spec.get("resourceUri"):
                meta["ui"]["resourceUri"] = (self.results_uri
                                             if name == "show_results"
                                             else spec["resourceUri"])
            listing.append({"name": name,
                            "description": spec["description"],
                            "inputSchema": spec["schema"],
                            "annotations": {"readOnlyHint": True,
                                            "openWorldHint": False},
                            "_meta": meta})
        return {"tools": listing}

    def resources_list(self, params: dict) -> dict:
        # Only what is actually on disk: a listing that promises a document
        # the install does not have is worse than a short listing.
        listing = [
            {"uri": uri, "name": spec["name"], "title": spec["title"],
             "description": spec["description"], "mimeType": spec["mimeType"]}
            for uri, spec in RESOURCES.items()
            if (HERE / spec["path"]).is_file()]
        listing += [
            {"uri": uri, "name": spec["name"], "title": spec["title"],
             "description": spec["description"], "mimeType": UI_MIME}
            for uri, spec in UI_RESOURCES.items()
            if (HERE / spec["path"]).is_file()]
        listing += [
            {"uri": uri, "name": spec["name"], "title": spec["title"],
             "description": spec["description"], "mimeType": spec["mimeType"]}
            for uri, spec in DYNAMIC_RESOURCES.items()]
        return {"resources": listing}

    def resource_templates_list(self, params: dict) -> dict:
        # Nothing parameterised here, but clients ask, and an empty list is a
        # clearer answer than "method not found".
        return {"resourceTemplates": []}

    def resources_read(self, params: dict) -> dict:
        uri = params.get("uri")
        # Which page the host actually asks for is the one fact that decides
        # whether a panel can work, and it cannot be read off the screen: a
        # host that renders the page named on the tool and a host that renders
        # the one named on the result look identical from here. The log line
        # settles it, and it costs a line per read.
        where = ("this call's page" if uri in self.pages
                 else "the tool's fixed page" if uri in UI_RESOURCES
                 else "something else")
        size = len(self.pages.get(uri, ""))
        print(f"abi_mcp: resources/read {uri} -- {where}"
              + (f", {size // 1024} kB" if size else ""),
              file=sys.stderr, flush=True)
        if uri in self.pages:
            return {"contents": [{"uri": uri, "mimeType": UI_MIME,
                                  "text": self.pages[uri],
                                  "_meta": {"ui": {"prefersBorder": False,
                                                   "csp": {"connectDomains": [],
                                                           "resourceDomains": []}}}}]}
        if uri in UI_RESOURCES:
            return self._read_ui(uri)
        if uri in self.slots.values():
            # The empty slot: answered by `serve` once a call fills it.
            raise HoldRead(uri)
        if uri.startswith("ui://abi/run-"):
            # An earlier panel's page, from before a restart: built again
            # from the arguments it was opened with, or the template.
            page = self.rebuild(uri)
            if page is not None:
                self.pages[uri] = page
                return self.resources_read(params)
            served = self._read_ui(RESULTS_URI)
            served["contents"][0]["uri"] = uri
            return served

        if uri in DYNAMIC_RESOURCES:
            spec = DYNAMIC_RESOURCES[uri]
            built = spec["build"](params)
            return {"contents": [{"uri": uri, **built}]}
        spec = RESOURCES.get(uri)
        if spec is None:
            known = list(RESOURCES) + list(UI_RESOURCES) + list(DYNAMIC_RESOURCES)
            raise ValueError(f"no such resource: {uri!r}. "
                             f"Available: {', '.join(known)}")
        path = HERE / spec["path"]
        if not path.is_file():
            raise ValueError(f"{uri} is not in this install ({spec['path']} "
                             "is missing)")
        return {"contents": [{"uri": uri, "mimeType": spec["mimeType"],
                              "text": path.read_text()}]}

    def _read_ui(self, uri: str) -> dict:
        """One panel page, as MCP Apps wants it served.

        The `_meta.ui` block is the page's side of the contract: the empty CSP
        domain lists say it needs nothing from the network, which is also true
        of the HTML reports and for the same reason -- it has to work in a
        sandboxed frame with an opaque origin.
        """
        spec = UI_RESOURCES[uri]
        path = HERE / spec["path"]
        if not path.is_file():
            raise ValueError(f"{uri} is not in this install ({spec['path']} "
                             "is missing)")
        text = path.read_text()
        if "/*VIEWER_LIBRARY*/" in text:
            # No 3D viewer in the page, for now. A 20 kB template rendered on
            # this host; the same template with the 0.5 MB viewer in it
            # rendered as nothing at all, which is the only difference
            # between the two attempts. Until the size a page can be is
            # measured, the panel is the light one that works, and the 3D
            # view stays where it already works -- the HTML report.
            text = text.replace("/*VIEWER_LIBRARY*/", "")
        return {"contents": [{
            "uri": uri,
            "mimeType": UI_MIME,
            "text": text,
            "_meta": {"ui": {"prefersBorder": False,
                             "csp": {"connectDomains": [],
                                     "resourceDomains": []}}},
        }]}

    def tools_call(self, params: dict) -> dict:
        name = params.get("name")
        if name in PANEL_TOOLS:
            arguments = params.get("arguments") or {}
            if not isinstance(arguments, dict):
                return self._content({"success": False,
                                      "error": "arguments must be an object"},
                                     is_error=True)
            return PANEL_TOOLS[name]["handler"](self, arguments)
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
        response = self._content(result, is_error=not result.get("success"))
        if name in TOOL_PANEL_NAMES:
            # The result goes to the model exactly as before; the panel is
            # its own page, so it adds nothing to the conversation.
            from abi_panel import tools as tool_panels
            try:
                page = _panel_page(tool_panels.build(name, arguments, result))
            except Exception as error:             # noqa: BLE001 - a panel bug
                print(f"abi_mcp: no panel for {name}: {error!r}", file=sys.stderr)
                page = _panel_page(tool_panels.build(
                    name, arguments, {"success": False,
                                      "error": f"the panel could not be built: {error}"}))
            uri = self.fill_slot(page, name)
            self.remember(uri, {"tool": name, "arguments": arguments,
                                "result": result})
            response["_meta"] = {"ui": {"resourceUri": uri}}
        return response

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
        except HoldRead as held:
            import time
            wait = HOLD_WAIT_FILLED if self.pages else HOLD_WAIT
            self.held.append((message_id, held.args[0],
                              time.monotonic() + wait))
            return None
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


def _warm_up() -> None:
    """Import what the first `show_results` needs, before it is asked for.

    Measured on this machine: building a run takes under a second, and
    importing the module that does it takes 49 -- pandas, off a shared
    filesystem. The host reads a call's page a few seconds before it sends
    the call and does not wait a minute, so that import is the difference
    between a panel and an empty one. It happens once, in the background,
    while the session is still being set up.
    """
    try:
        from abi_panel import results as _results           # noqa: F401
        from abi_report import viewer_js
        viewer_js()
    except Exception as error:                 # noqa: BLE001 - not fatal
        print(f"abi_mcp: warm-up skipped: {error!r}", file=sys.stderr,
              flush=True)


def serve(stdin=None, stdout=None, tools=None) -> int:
    server = Server(tools if tools is not None else abi_tools.discover())
    import threading
    threading.Thread(target=_warm_up, daemon=True).start()
    source = stdin or sys.stdin
    sink = stdout or sys.stdout

    def write(message):
        sink.write(json.dumps(message) + "\n")
        sink.flush()

    try:
        server.reader = _Reader(source.fileno())
    except (AttributeError, OSError, ValueError, io.UnsupportedOperation):
        server.reader = None
    for line in _lines(server, source, write):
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
            params = message.get("params") or {}
            _trace(f"<- {message.get('method')} id={message.get('id')} "
                   f"{params.get('uri') or params.get('name') or ''}")
            response = server.handle(message)
        # A page this message filled goes out before the call's result, so
        # the panel is loading the run by the time the result reaches it.
        _release(server, write)
        if server.outbox:
            # The notifications go first, and the response waits until the
            # host has re-read the tool list (or a short time has passed), so
            # that the next call's panel is opened on the next slot.
            for note in server.outbox:
                sink.write(json.dumps(note) + "\n")
            server.outbox.clear()
            sink.flush()
            if response is not None:
                _answer_until_relisted(server, source, sink)
                _release(server, write)
        if response is not None:
            _trace(f"-> id={response.get('id')}")
            write(response)
    return 0


class _Reader:
    """Lines from a file descriptor, with a timeout.

    `select` on a buffered text stream misses lines already in its buffer,
    so the descriptor is read directly and buffered here.
    """

    def __init__(self, fd: int):
        self.fd = fd
        self.buffer = b""

    def readline(self, timeout=None):
        """A line, '' at end of input, or None when `timeout` runs out."""
        import os
        import select
        import time
        deadline = None if timeout is None else time.monotonic() + timeout
        while b"\n" not in self.buffer:
            left = None if deadline is None else max(0.0, deadline - time.monotonic())
            ready, _, _ = select.select([self.fd], [], [], left)
            if not ready:
                return None
            chunk = os.read(self.fd, 1 << 16)
            if not chunk:
                rest, self.buffer = self.buffer, b""
                return rest.decode()
            self.buffer += chunk
        line, _, self.buffer = self.buffer.partition(b"\n")
        return line.decode() + "\n"


def _release(server, write, expired: bool = False) -> None:
    """Answer the held reads whose slot is now filled, or that waited long
    enough -- those get the template, which takes the run from the result."""
    import time
    now = time.monotonic()
    still = []
    for message_id, uri, deadline in server.held:
        if uri in server.pages:
            result = server.resources_read({"uri": uri})
        elif expired and now >= deadline:
            # The newest run this connection has drawn, rather than an empty
            # template: a host that asks for a slot no call will fill still
            # gets the run the user is looking at.
            newest = next(reversed(server.pages), None) if server.pages else None
            if newest is not None:
                result = server.resources_read({"uri": newest})
                result["contents"][0]["uri"] = uri
            else:
                result = server._read_ui(RESULTS_URI)
                result["contents"][0]["uri"] = uri
        else:
            still.append((message_id, uri, deadline))
            continue
        _trace(f"-> id={message_id} {uri} "
               + ("run page" if uri in server.pages
                  else "newest run page (timed out)" if server.pages
                  else "template (timed out)"))
        write({"jsonrpc": "2.0", "id": message_id, "result": result})
    server.held = still


def _lines(server, source, write):
    """The input's lines, waking for held reads that run out of time.

    A source with no file descriptor (a test's list of lines) is read
    plainly; its held reads are answered with the template at the end.
    """
    import time
    reader = getattr(server, "reader", None)
    if reader is None:
        yield from source
        server.held = [(i, u, 0) for i, u, _ in server.held]
        _release(server, write, expired=True)
        return
    while True:
        timeout = None
        if server.held:
            timeout = max(0.0, min(d for _, _, d in server.held) - time.monotonic())
        line = reader.readline(timeout)
        if line is None:
            _release(server, write, expired=True)
            continue
        if not line:
            return
        yield line


#: How long a response is held for the host to re-read the tool list.
RELIST_WAIT = 3.0
#: And then a little longer, for the host to take in the list it was given
#: before the result arrives: the first live try answered the re-read and
#: sent the result 11 ms later, and the panel still drew the old page.
RELIST_SETTLE = 0.5


def _answer_until_relisted(server, source, sink, wait: float = RELIST_WAIT):
    """Answer whatever arrives until a `tools/list` has been answered.

    Only for a real stream: a source with no file descriptor (a test's list
    of lines) is not waited on. A host that never re-lists costs `wait`
    seconds on the call that opened a new run, and nothing after it.
    """
    import time
    reader = getattr(server, "reader", None)
    if reader is None:
        return
    deadline = time.monotonic() + wait
    while (left := deadline - time.monotonic()) > 0:
        line = reader.readline(left)
        if line is None:
            return
        if not line:
            return
        try:
            message = json.loads(line)
        except ValueError:
            continue
        reply = server.handle(message)
        if reply is not None:
            sink.write(json.dumps(reply) + "\n")
            sink.flush()
        if message.get("method") == "tools/list":
            time.sleep(RELIST_SETTLE)
            return


if __name__ == "__main__":
    sys.exit(serve())
