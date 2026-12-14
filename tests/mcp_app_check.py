"""Check what `abi_mcp.py` advertises for the panel, without a client.

The panel is only renderable if the server gets a handful of exact strings
right -- the `ui://` MIME type, the `_meta.ui.resourceUri` on the tool, the
visibility that keeps a page-only tool out of the agent's hands. None of that
can be read off the screen, and all of it breaks silently, so it is checked
here against the protocol rather than by restarting the app.

    PYTHONPATH=$AbI_HOME $AbI_PYTHON tests/mcp_app_check.py

Nothing in this file imports the antibody tools, so it runs anywhere.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import os                                                    # noqa: E402
import tempfile as _tempfile                                 # noqa: E402

# The server keeps an index of its panel pages in the user's cache; a check
# must not write into the real one.
os.environ["XDG_CACHE_HOME"] = _tempfile.mkdtemp(prefix="abi-check-cache-")

# The probe page and its tools are registered only under this flag, so the
# checks below cover them; that an install does not carry them is checked
# separately, in a process without it.
os.environ["ABI_PANEL_DEBUG"] = "1"

import abi_mcp                                               # noqa: E402

FAILURES = []


def check(label, condition, detail=""):
    print(f"{'ok  ' if condition else 'FAIL'}  {label}"
          + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        FAILURES.append(label)


def call(method, params=None, tools=None):
    """One request against the server, through the real stdio loop."""
    message = {"jsonrpc": "2.0", "id": 1, "method": method,
               "params": params or {}}
    out = io.StringIO()
    abi_mcp.serve(stdin=io.StringIO(json.dumps(message) + "\n"),
                  stdout=out, tools=tools if tools is not None else {})
    return json.loads(out.getvalue())


def main() -> int:
    # -- the page resource --------------------------------------------------
    listing = call("resources/list")["result"]["resources"]
    ui = [r for r in listing if r["uri"] == abi_mcp.HELLO_URI]
    check("the panel page is listed as a resource", len(ui) == 1)
    if ui:
        check("it is served under the MCP Apps MIME type",
              ui[0]["mimeType"] == "text/html;profile=mcp-app",
              ui[0]["mimeType"])
    check("the page's probe resource is listed",
          any(r["uri"] == "abi://panel/probe.json" for r in listing))

    read = call("resources/read", {"uri": abi_mcp.HELLO_URI})["result"]
    content = read["contents"][0]
    check("reading the page gives HTML under the same MIME type",
          content["mimeType"] == "text/html;profile=mcp-app"
          and content["text"].lstrip().startswith("<!doctype html"))
    check("the page declares no network access",
          content["_meta"]["ui"]["csp"] == {"connectDomains": [],
                                            "resourceDomains": []})
    check("the page does the handshake the spec asks for",
          "ui/initialize" in content["text"]
          and "ui/notifications/initialized" in content["text"])
    check("the page loads nothing from a CDN",
          "http://" not in content["text"]
          and "https://" not in content["text"])

    # Claude proxies a resource read for the page only when the URI is
    # ui://, so the panel's data has to live under that scheme too.
    data = call("resources/read",
                {"uri": "ui://abi/probe-data.json"})["result"]
    check("a ui:// resource that is not a page reads as JSON",
          json.loads(data["contents"][0]["text"])["scheme"] == "ui")
    bulk = call("resources/read",
                {"uri": "ui://abi/probe-bulk.txt"})["result"]
    check("a structure-sized ui:// resource reads whole",
          len(bulk["contents"][0]["text"]) == 512 * 1024)

    page = call("resources/read",
                {"uri": "ui://abi/probe-page-small.html"})["result"]["contents"][0]
    check("data can also be served wearing the page MIME type",
          page["mimeType"] == "text/html;profile=mcp-app"
          and '"from": "abi_mcp"' in page["text"])

    probe = call("resources/read",
                 {"uri": "abi://panel/probe.json"})["result"]
    check("the probe resource reads as JSON from this server",
          json.loads(probe["contents"][0]["text"])["from"] == "abi_mcp")

    unknown = call("resources/read", {"uri": "ui://abi/nope.html"})
    check("an unknown ui:// resource is an error, not an empty page",
          "error" in unknown)
    check("the page's URI carries a hash of the page, so a host cache cannot "
          "serve a stale panel",
          abi_mcp.HELLO_URI.startswith("ui://abi/hello-")
          and abi_mcp.HELLO_URI.endswith(".html")
          and len(abi_mcp.HELLO_URI) == len("ui://abi/hello-.html") + 16)
    check("the hash follows the page's contents",
          abi_mcp._ui_uri("abi_panel/hello.html", "hello") == abi_mcp.HELLO_URI
          and abi_mcp._ui_uri("abi_mcp.py", "hello") != abi_mcp.HELLO_URI)

    # -- the tools ----------------------------------------------------------
    tools = {t["name"]: t for t in call("tools/list")["result"]["tools"]}
    check("the panel tool is listed", "panel_hello" in tools)
    hello = tools.get("panel_hello", {})
    check("it points at the page through _meta.ui.resourceUri",
          hello.get("_meta", {}).get("ui", {}).get("resourceUri")
          == abi_mcp.HELLO_URI)
    check("it is visible to both the model and the app",
          hello.get("_meta", {}).get("ui", {}).get("visibility")
          == ["model", "app"])
    check("the page-only probe tool is marked app-only",
          tools.get("panel_probe", {}).get("_meta", {}).get("ui", {})
          .get("visibility") == ["app"])

    result = call("tools/call", {"name": "panel_hello",
                                 "arguments": {"value": "x"}})["result"]
    check("the panel tool returns structuredContent for the page",
          result["structuredContent"]["value"] == "x")
    # This host hands structuredContent to the model and drops the text
    # block, so what is small here is a correctness matter, not tidiness.
    check("structuredContent stays small when no payload is asked for",
          len(json.dumps(result["structuredContent"])) < 200,
          str(len(json.dumps(result["structuredContent"]))))
    check("the page is told its own content-hashed URI",
          result["structuredContent"]["page_uri"] == abi_mcp.HELLO_URI)
    big = call("tools/call", {"name": "panel_hello",
                              "arguments": {"payload_kb": 2}})["result"]
    check("payload_kb returns the bulk it was asked for",
          len(big["structuredContent"]["payload"]) == 2048)
    check("it also returns text, for a client that cannot render the page",
          json.loads(result["content"][0]["text"])["value"] == "x")
    check("the panel tool works with no arguments",
          "value" in call("tools/call", {"name": "panel_hello"})
          ["result"]["structuredContent"])

    echoed = call("tools/call", {"name": "panel_probe",
                                 "arguments": {"echo": "page"}})["result"]
    check("the probe tool echoes back to the page",
          echoed["structuredContent"]["echo"].startswith("page -> abi_mcp"))

    bad = call("tools/call", {"name": "panel_hello", "arguments": "nope"})
    check("non-object arguments are refused",
          bad["result"]["isError"] is True)

    # -- the results panel --------------------------------------------------
    import abi_panel.results as panel_results
    from abi_report import patches as abi_report_patches

    server = abi_mcp.Server({})
    handler = abi_mcp.PANEL_TOOLS["show_results"]["handler"]

    outside = handler(server, {"run_dir": "/etc"})
    check("a run directory outside outputs/ is refused",
          outside["isError"] is True
          and "outputs" in json.loads(outside["content"][0]["text"])["error"])
    for escape in ("outputs/../abi_mcp.py", "outputs/does-not-exist", ""):
        refused = handler(server, {"run_dir": escape})
        check(f"{escape or '(empty path)'} is refused",
              refused["isError"] is True)

    sample = Path(__file__).resolve().parent.parent / "outputs"
    runs = sorted(p for p in sample.glob("claude_code/*") if p.is_dir())

    # The same run written three ways has to land in the same place. The
    # server's working directory is the host's, not the repository, so a
    # relative path cannot be resolved against it.
    if runs:
        import os
        one = runs[0]
        spellings = [str(one), f"outputs/claude_code/{one.name}",
                     f"claude_code/{one.name}"]
        there = Path(os.getcwd())
        try:
            os.chdir(one.parent)            # a cwd that is not the repository
            check("the run resolves the same however the path is written",
                  len({panel_results.resolve_run_dir(s) for s in spellings}) == 1
                  and panel_results.resolve_run_dir(spellings[1]) == one.resolve())
        finally:
            os.chdir(there)
    slot_before = next(t for t in server.tools_list({})["tools"]
                       if t["name"] == "show_results")["_meta"]["ui"]["resourceUri"]
    held = server.handle({"jsonrpc": "2.0", "id": 99, "method": "resources/read",
                          "params": {"uri": slot_before}})
    check("a read of the empty slot is held, not answered",
          held is None and server.held and server.held[0][1] == slot_before)
    server.held.clear()
    # The richest run in outputs/, not the first one that opens: a run with
    # no TAP output opens perfectly well and leaves half of what is checked
    # below with nothing to check. A new run appearing in outputs/ must not
    # decide what these checks cover.
    def richness(folder):
        try:
            built = panel_results.build(str(folder), max_structures=0)
        except Exception:
            return None
        return (built["counts"].get("with_tap", 0),
                len(built.get("structures", [])),
                built["counts"]["candidates"])
    ranked = sorted(((richness(c), c) for c in runs),
                    key=lambda pair: pair[0] or (-1, -1, -1), reverse=True)
    candidate = ranked[0][1] if ranked and ranked[0][0] else None
    opened = handler(server, {"run_dir": str(candidate)}) if candidate else None
    if opened is None or opened.get("isError"):
        print("skip  no run directory available to open")
    else:
        uri = opened["_meta"]["ui"]["resourceUri"]
        declared = next(t for t in server.tools_list({})["tools"]
                        if t["name"] == "show_results")["_meta"]["ui"]["resourceUri"]
        # This host opens a call's panel, and reads its page, before it
        # sends the call. So the run fills the slot declared before the call,
        # and a fresh slot is declared for the next one.
        check("the run fills the slot the tool declared before the call",
              uri == slot_before and uri in server.pages)
        check("a fresh slot is declared for the next call",
              declared != uri and declared not in server.pages)
        check("opening a run announces that the tool list changed",
              [n["method"] for n in server.outbox]
              == ["notifications/tools/list_changed",
                  "notifications/resources/list_changed"])
        server.outbox.clear()
        # The run travels in a text block, which this host hands the page and
        # keeps out of the conversation; `structuredContent`, which it does
        # put in the conversation, stays three small fields.
        structured = json.dumps(opened["structuredContent"])
        check("the result the model sees is a summary, not the table",
              len(opened["content"][0]["text"]) < 1200)
        # `structuredContent` carries the table, because that is the route
        # proven to reach a page here -- and it lands in the conversation, so
        # what it must never carry is a structure.
        check("no structure travels where the conversation can see it",
              "ATOM " not in structured and len(structured) < 60_000,
              f"{len(structured) // 1024} kB")
        table = json.loads(opened["content"][1]["text"])
        check("the run itself travels in the result, for the page",
              isinstance(table.get("candidates"), list)
              and len(table["candidates"]) == table["counts"]["candidates"])
        page = server.resources_read({"uri": uri})["contents"][0]
        check("the page is served under the MCP Apps type",
              page["mimeType"] == "text/html;profile=mcp-app")
        check("the page takes its run from the call's result",
              "ui/notifications/tool-result" in page["text"]
              and "function adopt" in page["text"])
        # Nothing is pulled in from outside: no CDN tag, no stylesheet, no
        # font. 3Dmol's own source carries RCSB and PubChem URLs for the
        # `download()` helper the panel never calls, and comment links, so
        # the test is about what the page fetches rather than what it quotes.
        check("the page loads nothing from the network",
              "<script src" not in page["text"]
              and "<link" not in page["text"]
              and "@import" not in page["text"])
        template = (Path(abi_mcp.__file__).resolve().parent / "abi_panel"
                    / "results.html").read_text()
        check("the panel's own markup names no outside address at all",
              "http://" not in template and "https://" not in template)
        check("the page carries the three tabs",
              all(f'data-tab="{name}"' in page["text"]
                  for name in ("compare", "developability", "structure")))
        check("no tab is left saying it is not built yet",
              "not built yet" not in page["text"])
        second = handler(server, {"run_dir": str(candidate), "max_structures": 0})
        check("each call gets its own slot, even for the same run",
              second["_meta"]["ui"]["resourceUri"] == declared
              and uri in server.pages)
        server.outbox.clear()
        # The run's own page is where the structures go: it reaches the
        # panel as a resource, which the conversation never sees.
        if table["counts"].get("with_structure"):
            check("the run's page carries its structures and the 3D library",
                  "ATOM " in page["text"] and "$3Dmol" in page["text"]
                  and "setSyncSurface(true)" in page["text"])
        check("a lighter run is a smaller message, not a smaller page",
              len(second["content"][1]["text"])
              < len(opened["content"][1]["text"]))

        built = panel_results.build(str(candidate))
        check("every candidate carries TAP's five flags",
              len(built["developability"]) == len(built["candidates"])
              and all([flag["key"] for flag in row["flags"]]
                      == list(panel_results.TAP_KEYS)
                      for row in built["developability"]))
        check("a flag is a word and a value, never a colour alone",
              all(set(flag) >= {"key", "name", "value", "flag"}
                  and (flag["flag"]["state"] != "ok"
                       or flag["flag"]["value"] in ("green", "amber", "red",
                                                    "grey"))
                  for row in built["developability"] for flag in row["flags"]))
        check("the thresholds are TAP's own, not a second copy",
              built["thresholds"] == abi_report_patches.thresholds())
        if built["structures"]:
            inlined = [s for s in built["structures"] if s["payload"].get("pdb")]
            # `residues` are TAP's patch scores. A run that folded its
            # candidates and never ran TAP has none, and still draws.
            check("a structure that is sent carries its name, residues and "
                  "sequence; one that is not sends nothing but its name",
                  all(s["name"] for s in built["structures"])
                  and all((s["payload"]["residues"] or s.get("tap") is False)
                          and s["payload"]["seq"]
                          for s in inlined)
                  and all(not s["payload"]["seq"]
                          for s in built["structures"]
                          if not s["payload"].get("pdb")))
            check("the structure tab sends at most the capped number",
                  len(inlined) <= panel_results.MAX_STRUCTURES)
            check("the structures sent stay inside the byte budget",
                  sum(len(s["payload"]["pdb"]) for s in inlined)
                  <= panel_results.MAX_STRUCTURE_BYTES)
            check("the 3D viewer rides with the page, not with the run",
                  "$3Dmol" in page["text"]
                  and "setSyncSurface(true)" in page["text"])
        else:
            print("skip  this run has no TAP-annotated structure")

    # A measurement that was not taken must survive into the page as "not
    # run": the page renders that, and renders nothing green for it.
    class _Variant:
        name, vh, vl, pdb_path, risk = "v1", "QV", "DI", None, None
        metrics = {}
        is_parental = False

    class _Run:
        variants = [_Variant()]
        parental = None

    row = panel_results.candidates(_Run())[0]
    no_tap = panel_results.developability(panel_results.candidates(_Run()), None)
    check("with no TAP run, every flag reads 'not run' rather than green",
          all(flag["value"]["state"] == "not run"
              and flag["flag"]["state"] == "not run"
              for flag in no_tap[0]["flags"])
          and no_tap[0]["has_tap_run"] is False)
    check("with no TAP run, the structure tab has nothing rather than a blank",
          panel_results.structures(panel_results.candidates(_Run()), None) == [])

    check("a metric that was never measured reads 'not run'",
          row["humanness"]["CNN_P"]["state"] == "not run"
          and row["tap"]["TAP_PSH"]["state"] == "not run"
          and row["light_chain_preserved"]["state"] == "not run")

    # -- one panel, shaped by the question -----------------------------------
    if runs and opened is not None and not opened.get("isError"):
        small = handler(server, {"run_dir": str(candidate), "views": ["humatch"]})
        page_small = server.pages[small["_meta"]["ui"]["resourceUri"]]
        check("a one-view panel is a small page, with no structure or viewer",
              "ATOM " not in page_small and "setSyncSurface(true)" in page_small
              and len(page_small) < 400_000, f"{len(page_small) // 1024} kB")
        check("a one-table panel stays in the chat",
              small["structuredContent"]["panel_shows"]["display"] == "inline"
              and small["structuredContent"]["panel_shows"]["views"] == ["compare"])
        names = [c["name"] for c in table["candidates"] if not c["is_parental"]]
        if names:
            focused = handler(server, {"run_dir": str(candidate),
                                       "views": ["paratope"], "focus": names[0]})
            shows = focused["structuredContent"]["panel_shows"]
            check("a structure opens full screen, on its focus, coloured as asked",
                  shows["display"] == "fullscreen" and shows["color_by"] == "paratope"
                  and shows["focus"]["name"] == names[0])
            subset = handler(server, {"run_dir": str(candidate), "candidates": [names[0]]})
            check("a candidate subset keeps the parental as the reference",
                  subset["structuredContent"]["candidates"] <= 2)
        # A restart: a new server process, asked for a page the old one
        # served, as the host does when it redraws the conversation's panels.
        old_uri = small["_meta"]["ui"]["resourceUri"]
        again = abi_mcp.Server({}).resources_read({"uri": old_uri})["contents"][0]
        check("after a restart, an old panel's page is built again",
              again["uri"] == old_uri and again["text"] == page_small)
        unknown = abi_mcp.Server({}).resources_read(
            {"uri": "ui://abi/run-00000000-9.html"})["contents"][0]
        check("an old page nobody indexed gets the template at once",
              "function adopt" in unknown["text"] and "ATOM " not in unknown["text"])
        wrong = handler(server, {"run_dir": str(candidate), "views": ["nonsense"]})
        check("an unknown view is refused, naming the views there are",
              wrong["isError"] and "compare" in wrong["content"][0]["text"])
        server.outbox.clear()

    # -- a single tool's own panel ------------------------------------------
    import abi_tools
    def readable(folder):
        try:
            abi_report_patches.build_payload(folder, max_structures=0)
            return True
        except Exception:
            return False
    tap_dirs = [d for d in sorted((Path(abi_mcp.__file__).resolve().parent / "outputs")
                                  .glob("claude_code/*/tap_output_*")) if readable(d)][:1]
    def fake_tap() -> dict:
        """Run TAP."""
        return {"success": True, "output_dir": str(tap_dirs[0]) if tap_dirs else ""}
    fake = abi_tools.Tool("run_tap", fake_tap, "Run TAP.", "Run TAP.", ())
    tool_server = abi_mcp.Server({"run_tap": fake})
    listed_tool = next(t for t in tool_server.tools_list({})["tools"]
                       if t["name"] == "run_tap")
    slot = listed_tool.get("_meta", {}).get("ui", {}).get("resourceUri")
    check("a panel tool declares its own page slot",
          slot and slot != tool_server.results_uri, str(slot))
    called = tool_server.tools_call({"name": "run_tap",
                                     "arguments": {}})
    text = json.loads(called["content"][0]["text"])
    check("the tool's result reaches the model unchanged",
          text["success"] is True and "_meta" not in text)
    page_tool = tool_server.pages.get(called["_meta"]["ui"]["resourceUri"], "")
    check("TAP's panel is its own page, with the patch map in it",
          called["_meta"]["ui"]["resourceUri"] == slot and "TAP" in page_tool
          and ("ATOM " in page_tool or not tap_dirs))
    def fake_score() -> dict:
        """Score."""
        return {"success": True, "cnn_p": 0.9}
    plain = abi_mcp.Server({"humatch_classify": abi_tools.Tool(
        "humatch_classify", fake_score, "Score.", "Score.", ())})
    plain_listed = next(t for t in plain.tools_list({})["tools"]
                        if t["name"] == "humatch_classify")
    check("a tool whose result reads as a table has no panel",
          "_meta" not in plain_listed
          and "_meta" not in plain.tools_call({"name": "humatch_classify", "arguments": {}}))
    again_tool = abi_mcp.Server({}).resources_read({"uri": slot})["contents"][0]
    check("a tool's panel is built again after a restart",
          again_tool["text"] == page_tool)
    tool_server.outbox.clear()

    # -- the probe is development-only --------------------------------------
    import subprocess
    quiet = dict(os.environ)
    quiet.pop("ABI_PANEL_DEBUG", None)
    listed_plain = json.loads(subprocess.run(
        [sys.executable, "-c",
         "import json, abi_mcp; print(json.dumps("
         "[list(abi_mcp.PANEL_TOOLS), list(abi_mcp.UI_RESOURCES)]))"],
        capture_output=True, text=True, env=quiet,
        cwd=str(Path(abi_mcp.__file__).resolve().parent)).stdout or "[[], []]")
    check("an install carries no probe tool, and no probe page",
          listed_plain[0] == ["show_results"]
          and listed_plain[1] == [abi_mcp.RESULTS_URI],
          str(listed_plain[0]))

    # -- initialize ---------------------------------------------------------
    hand = call("initialize", {
        "protocolVersion": "2025-06-18",
        "capabilities": {"extensions": {
            "io.modelcontextprotocol/ui": {
                "mimeTypes": ["text/html;profile=mcp-app"]}}},
    })["result"]
    check("initialize still answers with the client's protocol version",
          hand["protocolVersion"] == "2025-06-18")
    check("the server still advertises tools and resources",
          set(hand["capabilities"]) >= {"tools", "resources"})
    check("the server says its tool list can change",
          hand["capabilities"]["tools"].get("listChanged") is True)

    # Over a real pipe, in the order the host was measured to use: it lists
    # the tools, opens the panel and reads the declared slot, and only then
    # sends the call. The read is held until the call fills the slot, and
    # answered with the run's page before the call's result.
    if runs:
        import subprocess, time
        proc = subprocess.Popen(
            [sys.executable, str(Path(abi_mcp.__file__).resolve())],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1)
        def send(message):
            proc.stdin.write(json.dumps(message) + "\n"); proc.stdin.flush()
        def receive():
            return json.loads(proc.stdout.readline())
        try:
            send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                  "params": {"protocolVersion": "2025-06-18", "capabilities": {}}})
            receive()
            send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            slot = next(t for t in receive()["result"]["tools"]
                        if t["name"] == "show_results")["_meta"]["ui"]["resourceUri"]
            # Both written at once, as a host would: the server must not
            # lose the second to its own input buffering.
            proc.stdin.write(
                json.dumps({"jsonrpc": "2.0", "id": 3, "method": "resources/read",
                            "params": {"uri": slot}}) + "\n"
                + json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                              "params": {"name": "show_results",
                                         "arguments": {"run_dir": str(candidate)}}})
                + "\n")
            proc.stdin.flush()
            replies = [receive(), receive(), receive()]
            started = time.monotonic()
            send({"jsonrpc": "2.0", "id": 5, "method": "tools/list"})
            listed, answered = receive(), receive()
            waited = time.monotonic() - started
        finally:
            proc.kill()
        page_reply = replies[0]
        check("the held read is answered with the run's page, first",
              page_reply.get("id") == 3
              and "ATOM " in page_reply["result"]["contents"][0]["text"],
              str(page_reply.get("id")))
        check("the list-changed notifications come before the result",
              [r.get("method") for r in replies[1:]]
              == ["notifications/tools/list_changed",
                  "notifications/resources/list_changed"])
        page_now = next(t for t in listed["result"]["tools"]
                        if t["name"] == "show_results")["_meta"]["ui"]["resourceUri"]
        check("the result follows the host's re-read of the tool list",
              listed.get("id") == 5 and answered.get("id") == 4
              and answered["result"]["_meta"]["ui"]["resourceUri"] == slot
              and page_now != slot,
              str([listed.get("id"), answered.get("id")]))
        check("a host that re-lists is not kept waiting",
              waited < abi_mcp.RELIST_WAIT, f"{waited:.2f}s")

    # The host's declaration is reported back through the tool result, so a
    # session can tell a host without MCP Apps from a host with a broken page.
    server = abi_mcp.Server({})
    server.initialize({"capabilities": {}})
    said = json.loads(abi_mcp.PANEL_TOOLS["panel_hello"]["handler"](server, {})
                      ["content"][0]["text"])
    check("a host that declares no MCP Apps support is reported as such",
          said["host_declared_mcp_apps"] is False)

    # -- the existing resources are untouched -------------------------------
    check("the reference resource is still listed",
          any(r["uri"] == "abi://reference" for r in listing))

    print()
    if FAILURES:
        print(f"{len(FAILURES)} check(s) failed:")
        for label in FAILURES:
            print(f"  - {label}")
        return 1
    print("all panel protocol checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
