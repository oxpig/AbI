"""Run the panel page's own code, with a run delivered the way the host does.

`mcp_app_check.py` checks what the server advertises. Nothing checked what
the page *does*, and the page is where the panel actually failed: a single
top-level read of the run data threw while the page was still empty, and a
script that throws renders as a blank box. On screen that is indistinguishable
from a page that never loaded, so two rounds were spent blaming the host.

So the script is executed here, under a document stub small enough to read, in
two conditions:

  * loaded with no run, which is how the host serves it; and
  * handed a real `show_results` result as `ui/notifications/tool-result`.

It needs `node`, and skips rather than fails without one.

    PYTHONPATH=$AbI_HOME $AbI_PYTHON tests/panel_page_check.py
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import os                                                    # noqa: E402
import tempfile as _tempfile                                 # noqa: E402

# The server keeps an index of its panel pages in the user's cache; a check
# must not write into the real one.
os.environ["XDG_CACHE_HOME"] = _tempfile.mkdtemp(prefix="abi-check-cache-")

import abi_mcp                                               # noqa: E402
from abi_panel import results as panel_results            # noqa: E402

HARNESS = r"""
// A document stub: enough of one for the panel, and no more. Every element
// is made on demand and remembers what was written into it, which is all the
// assertions below need.
const nodes = {};
const make = (id) => ({
  id, innerHTML: "", textContent: "", hidden: false,
  dataset: {}, style: { setProperty() {}, height: "" },
  scrollWidth: 800, scrollHeight: 600,
  // Clicks matter for the one control the user presses, so a node keeps
  // its click handlers and `click()` runs them.
  handlers: {},
  addEventListener(type, fn) { (this.handlers[type] = this.handlers[type] || []).push(fn); },
  removeEventListener() {},
  click() { for (const fn of this.handlers.click || []) fn({ target: this }); },
  querySelectorAll: () => [], querySelector: () => null,
  closest: () => null, getAttribute: () => null, setAttribute() {},
});
const node_for = (id) => (nodes[id] = nodes[id] || make(id));

const tabs = ["compare", "developability", "structure", "mutations", "files"].map((name) => {
  const node = make("tab-button-" + name);
  node.dataset.tab = name;
  return node;
});

globalThis.document = {
  getElementById: node_for,
  querySelector: (sel) => (sel === ".tabs" ? node_for("tabs")
    : sel === ".card:not([hidden]) .status" ? node_for("status") : null),
  querySelectorAll: (sel) => (sel === ".tab" ? tabs : []),
  documentElement: { dataset: {}, style: { setProperty() {} } },
  addEventListener() {},
  get body() { return node_for("body"); },
  readyState: "complete",
};
document.getElementById("panel-data").textContent = "/*PANEL_DATA*/";

const sent = [];
const listeners = [];
globalThis.window = {
  parent: { postMessage: (m) => sent.push(m) },
  addEventListener: (type, fn) => { if (type === "message") listeners.push(fn); },
  removeEventListener: (type, fn) => {
    const at = listeners.indexOf(fn);
    if (at >= 0) listeners.splice(at, 1);
  },
};
globalThis.deliver = (message) => {
  for (const fn of listeners.slice()) fn({ data: message });
};
globalThis.sent = sent;
globalThis.panelNodes = nodes;
// node defines `navigator` as a getter, so it cannot be assigned later.
globalThis.copiedText = "";
Object.defineProperty(globalThis, "navigator", {
  configurable: true,
  value: { clipboard: { writeText: (t) => {
    if (globalThis.clipboardRefuses) return Promise.reject(new Error("denied"));
    globalThis.copiedText = t; return Promise.resolve();
  } } },
});
"""

CHECKS = r"""
(async () => {
const tick = () => new Promise((resolve) => setTimeout(resolve, 0));
const out = { sent_methods: sent.map((m) => m.method).filter(Boolean) };
// Everything the page sent before the host answered `ui/initialize`. The
// spec allows only the initialize request itself there.
out.before_init = out.sent_methods.slice();
out.empty_text = (panelNodes["tab-compare"] || {}).innerHTML || "";
const init = sent.find((m) => m.method === "ui/initialize");
if (init) deliver({ jsonrpc: "2.0", id: init.id,
                    result: { protocolVersion: "2026-01-26", hostContext: {} } });
await tick(); await tick();
out.after_init = sent.map((m) => m.method).filter(Boolean);
deliver(TOOL_RESULT);
out.after_text = (panelNodes["tab-compare"] || {}).innerHTML || "";
out.title = (panelNodes["title"] || {}).textContent || "";
out.context = sent.filter((m) => m.method === "ui/update-model-context")
                  .map((m) => m.params.content[0].text);
// Every tab is rendered, because a tab that throws when it is opened is the
// same blank box as a page that throws when it loads.
for (const name of ["developability", "structure", "mutations", "files"]) {
  show(name);
  out[name] = (panelNodes["tab-" + name] || {}).innerHTML || "";
}
for (const id of ["picker", "sname", "view", "seq"]) {
  out[id] = (panelNodes[id] || {}).innerHTML || "";
}
// The result now carries only a summary: the run is built into the page.
// The template still has to find a table in structuredContent when a host
// puts one there, so these shapes carry the table under `payload`.
const SUMMARY_ONLY = TOOL_RESULT.params.result.structuredContent;
TOOL_RESULT.params.result.structuredContent = Object.assign({}, SUMMARY_ONLY,
  { payload: JSON.parse(TOOL_RESULT.params.result.content[1].text) });
// The new tabs' own actions, called directly: the stub has no events.
for (const scheme of ["paratope", "flex", "muts", "patches"]) {
  setScheme(scheme);
  out["legend_" + scheme] = (panelNodes["legend"] || {}).innerHTML || "";
}
// Hiding a candidate: the view loses it, the run does not.
const hideName = (DATA.candidates.find((c) => !c.is_parental)
                  || DATA.candidates[0] || {}).name;
out.hide_name = hideName || "";
out.candidates_before = DATA.candidates.length;
if (hideName) {
  HIDDEN.add(hideName);
  rehide();
  out.hidden_compare = (panelNodes["tab-compare"] || {}).innerHTML || "";
  show("developability");
  out.hidden_developability = (panelNodes["tab-developability"] || {}).innerHTML || "";
  show("mutations");
  out.hidden_mutations = (panelNodes["tab-mutations"] || {}).innerHTML || "";
  out.hidden_picker = (panelNodes["picker"] || {}).innerHTML || "";
  out.hidden_bar = (panelNodes["hiddenbar"] || {}).innerHTML || "";
  out.picker_crosses = ((panelNodes["picker"] || {}).innerHTML || "")
    .split("hidebtn").length - 1;
  out.mut_crosses = ((panelNodes["tab-mutations"] || {}).innerHTML || "")
    .split("hidebtn").length - 1;
  out.candidates_after_hide = DATA.candidates.length;
  HIDDEN.clear();
  rehide();
  show("compare");
  out.restored_compare = (panelNodes["tab-compare"] || {}).innerHTML || "";
}

const firstSub = ((DATA.mutations || {}).rows || [])[0];
if (firstSub) {
  openOnStructure(firstSub);
  out.sname_after_open = (panelNodes["sname"] || {}).innerHTML || "";
}
// A residue clicked in the 3D view is a selection like a table row. The
// structure tab had no status line at all, so that click gave the user
// nothing to press -- the one place she looked first.
const firstRes = (typeof SEQ !== "undefined" ? SEQ : [])[0];
if (firstRes) {
  show("structure");
  pick(firstRes.c, firstRes.i);
  out.structure_pick = (panelNodes["status"] || {}).innerHTML || "";
  out.structure_pick_text = (panelNodes["asktext"] || {}).textContent || "";
}
FILE.sort = 0; FILE.desc = true; FILE.filter = "";
redrawFiles();
out.files_sorted = (panelNodes["tab-files"] || {}).innerHTML || "";
out.csv_head = (DATA.files || []).length
  ? csvOf(fileRows(), DATA.files[FILE.index].columns, ",").split("\n")[0] : "";
selectRow(null, "candidate TEST_PICK: CNN_P 1");
out.context_after_pick = sent.filter((m) => m.method === "ui/update-model-context")
                             .map((m) => m.params.content[0].text);
// A selection has to be actionable in both places the page is seen: in the
// panel, where it already reached the model, and in the same page opened as
// a file, where the button is the only way back. The button is the same one;
// what it does on a click is what differs, so both clicks are made here.
out.ask_button = (panelNodes["status"] || {}).innerHTML || "";
// The button writes no question -- the user writes that. In a panel it
// hands the selection to the model as context and says so; opened as a
// file, where there is no conversation to hand it to, it puts the
// selection on screen for the user to carry over.
panelNodes["askbtn"].click();
await tick(); await tick();
out.ask_after_panel = (panelNodes["asktext"] || {}).textContent || "";
out.context_after_button = sent.filter((m) => m.method === "ui/update-model-context")
                               .map((m) => m.params.content[0].text);
// The press also says so in the conversation, because model context alone
// is invisible and a button that shows nothing is not believed.
const posted = sent.find((m) => m.method === "ui/message");
// This host rejects a bare object here: content is an array.
out.chat_shape_ok = sent.filter((m) => m.method === "ui/message")
                        .every((m) => Array.isArray(m.params.content));
out.chat_after_button = sent.filter((m) => m.method === "ui/message")
                            .map((m) => m.params.content[0].text);
if (posted) deliver({ jsonrpc: "2.0", id: posted.id, result: {} });
await tick(); await tick();
out.ask_after_sent = (panelNodes["asktext"] || {}).textContent || "";
initialized = false;
panelNodes["askbtn"].handlers = {};
selectRow(null, "candidate TEST_PICK: CNN_P 1");
panelNodes["askbtn"].click();
await tick(); await tick();
out.ask_box_as_file = (panelNodes["askbox"] || {}).value || "";
out.ask_text_as_file = (panelNodes["asktext"] || {}).textContent || "";
initialized = true;
// The route this host is known to deliver, on its own: a result with no
// text content at all, only structuredContent.
deliver({ method: "ui/notifications/tool-result", params: { result: {
  structuredContent: TOOL_RESULT.params.result.structuredContent } } });
out.structured_only = (panelNodes["tab-compare"] || {}).innerHTML || "";
// The spec's shape: params are the CallToolResult itself, with no wrapper.
deliver({ method: "ui/notifications/tool-result",
          params: { structuredContent: TOOL_RESULT.params.result.structuredContent } });
out.unwrapped = (panelNodes["tab-compare"] || {}).innerHTML || "";
// What this host was seen to deliver: structuredContent serialised into the
// one text block, so the first JSON the page meets is the summary, whose
// `candidates` is a count. The table under its `payload` must still be found.
deliver({ method: "ui/notifications/tool-result", params: {
  content: [{ type: "text",
              text: JSON.stringify(TOOL_RESULT.params.result.structuredContent) }],
  structuredContent: TOOL_RESULT.params.result.structuredContent } });
out.serialised = (panelNodes["tab-compare"] || {}).innerHTML || "";
out.title_serialised = (panelNodes["title"] || {}).textContent || "";
// The template, given only the summary, says no table came -- it does not
// sit on "Opening the run", and does not draw the summary as a table.
deliver({ method: "ui/notifications/tool-result", params: {
  content: [{ type: "text", text: JSON.stringify(SUMMARY_ONLY) }],
  structuredContent: SUMMARY_ONLY } });
out.summary_only = (panelNodes["tab-compare"] || {}).innerHTML || "";
// A result that makes drawing throw must say so, not sit on "Opening the run".
deliver({ method: "ui/notifications/tool-result", params: { structuredContent: {
  payload: { candidates: [null], counts: {} } } } });
out.broken_text = (panelNodes["tab-compare"] || {}).innerHTML || "";
out.context_after_error = sent.filter((m) => m.method === "ui/update-model-context")
                              .map((m) => m.params.content[0].text);
// process.exit right after a large write to a pipe cuts it off; exit once
// the write has gone.
process.stdout.write(JSON.stringify(out) + "\n", () => process.exit(0));
})();
"""

FAILURES = []


def check(label, condition, detail=""):
    print(f"{'ok  ' if condition else 'FAIL'}  {label}"
          + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        FAILURES.append(label)


def main() -> int:
    node = shutil.which("node")
    if not node:
        print("skip  node is not installed; the page's code was not run")
        return 0

    page = (Path(abi_mcp.__file__).resolve().parent / "abi_panel"
            / "results.html").read_text()
    script = re.findall(r"<script>(.*?)</script>", page, re.S)[-1]

    runs = sorted(p for p in (Path(abi_mcp.__file__).resolve().parent
                              / "outputs").glob("claude_code/*") if p.is_dir())
    # The richest run, not the first that opens: a run with no TAP output
    # draws a table and nothing else, and these checks are about the rest.
    def score(folder):
        opened = abi_mcp.PANEL_TOOLS["show_results"]["handler"](
            abi_mcp.Server({}), {"run_dir": str(folder), "max_structures": 1})
        if opened.get("isError"):
            return None, None
        built = json.loads(opened["content"][1]["text"])
        return (built["counts"].get("with_tap", 0),
                built["counts"].get("structures_inlined", 0)), opened
    scored = [(rank, opened) for rank, opened in map(score, runs) if rank]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    result = scored[0][1] if scored else None
    if result is None:
        print("skip  no run directory to deliver")
        return 0

    notification = {"jsonrpc": "2.0", "method": "ui/notifications/tool-result",
                    "params": {"result": result}}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "page.js"
        path.write_text(HARNESS
                        + "\nconst TOOL_RESULT = "
                        + json.dumps(notification) + ";\n"
                        + script + "\n" + CHECKS)
        done = subprocess.run([node, str(path)], capture_output=True, text=True)

    check("the page runs with no run in it, instead of throwing",
          done.returncode == 0, done.stderr.strip()[-400:])
    if done.returncode != 0:
        print("\n1 check(s) failed:\n  - the page's script threw on load")
        return 1

    out = json.loads(done.stdout.strip().split("\n")[-1])
    table = json.loads(result["content"][1]["text"])
    first = table["candidates"][0]["name"]

    check("an empty page says it is waiting rather than showing nothing",
          "Opening the run" in out["empty_text"])
    check("the page asks the host to initialise it",
          "ui/initialize" in out["sent_methods"])
    check("a delivered result draws the candidates",
          "<table" in out["after_text"] and first in out["after_text"])
    check("the header counts the candidates it drew",
          str(table["counts"]["candidates"]) in out["title"])
    check("the panel reports back what it drew",
          any("drawing" in line for line in out["context"]))
    if table["counts"].get("with_tap"):
        check("the developability tab renders its flags",
              "<table" in out["developability"]
              and "green" in out["developability"] + "amber" + "red")
    else:
        check("a run with no TAP says so in the developability tab",
              "not run" in out["developability"].lower()
              or "no TAP" in out["developability"], out["developability"][:160])
    structure_names = [s["name"] for s in table.get("structures", [])]
    if structure_names:
        check("the structure tab lists the antibodies and labels the one shown",
              all(name in out["picker"] for name in structure_names)
              and structure_names[0] in out["sname"])
        check("the sequence strip is drawn without a 3D viewer present",
              "srow" in out["seq"] and "No 3D view" in out["view"])
    else:
        check("a run with no TAP structure says so in the structure tab",
              "No TAP" in out["structure"])

    # A run that folded a structure and wrote nothing else has no parental
    # and no CSV. Those tabs then have to say so, not draw, and the checks
    # below cover what the run can actually exercise.
    if table["mutations"]["parental"]:
        check("the mutations tab lists substitutions against the parental",
              "substitution" in out["mutations"]
              and table["mutations"]["parental"] in out["mutations"]
              and "→" in out["mutations"], out["mutations"][:160])
    else:
        check("a run with no parental says so in the mutations tab",
              "empty" in out["mutations"], out["mutations"][:160])
    if table["files"]:
        check("the files tab lists the run's CSVs and draws one",
              "<select" in out["files"] and "<table" in out["files"]
              and table["files"][0]["name"] in out["files"])
        check("the files tab sorts by a clicked column",
              "▼" in out["files_sorted"])
        check("a file exports with its header row",
              out["csv_head"].startswith(table["files"][0]["columns"][0]),
              out["csv_head"][:80])
    else:
        check("a run with no CSV says so in the files tab, and nothing throws",
              "no CSV files" in out["files"], out["files"][:160])
    if out.get("structure_pick") is not None:
        check("a residue clicked on the structure gives the same button",
              "Ask" in out["structure_pick"]
              and "residue" in (out.get("structure_pick_text") or ""),
              out["structure_pick"][:160])
    check("a selection gives the user something to press",
          "Ask" in out["ask_button"], out["ask_button"])
    check("the button writes no question of its own",
          "?" not in (out.get("ask_after_panel") or ""),
          out.get("ask_after_panel") or "")
    check("in the panel the button hands the selection to the model",
          any("TEST_PICK" in line for line in out["context_after_button"]),
          str(out["context_after_button"])[:160])
    check("once the chat has it, the panel says so",
          "chat" in (out.get("ask_after_sent") or ""),
          out.get("ask_after_sent") or "")
    check("the chat line is sent as an array, which this host requires",
          out.get("chat_shape_ok") is True)
    check("the press says in the chat what was selected",
          any("TEST_PICK" in line for line in out.get("chat_after_button") or []),
          str(out.get("chat_after_button") or []))
    check("what it puts in the chat is the selection, not a question",
          all("?" not in line for line in out.get("chat_after_button") or []),
          str(out.get("chat_after_button") or []))
    check("rendered as a file it shows the selection to carry over",
          "TEST_PICK" in (out.get("ask_box_as_file") or ""),
          out.get("ask_box_as_file") or "")
    drawn = ("after_text", "developability", "mutations", "files")
    template = (Path(abi_mcp.__file__).resolve().parent
                / "abi_panel" / "results.html").read_text()
    card = template.split('id="tab-structure"')[1].split("</div>\n<div")[0]
    name = out.get("hide_name") or ""
    check("a hidden candidate leaves every view",
          bool(name) and all(name not in (out.get(k) or "")
                             for k in ("hidden_compare", "hidden_developability",
                                       "hidden_mutations", "hidden_picker")),
          "still in: " + ", ".join(k for k in
              ("hidden_compare", "hidden_developability",
               "hidden_mutations", "hidden_picker")
              if name and name in (out.get(k) or "")))
    check("a candidate can be hidden from wherever it is named",
          (out.get("picker_crosses") or 0) > 0 and (out.get("mut_crosses") or 0) > 0,
          f'picker {out.get("picker_crosses")}, mutations {out.get("mut_crosses")}')
    check("hiding takes nothing out of the run",
          out.get("candidates_before") == out.get("candidates_after_hide"),
          f'{out.get("candidates_before")} -> {out.get("candidates_after_hide")}')
    check("the page says what it is hiding, and offers it back",
          name in (out.get("hidden_bar") or "")
          and "show all" in (out.get("hidden_bar") or ""),
          out.get("hidden_bar") or "")
    check("showing all brings the candidate back",
          name in (out.get("restored_compare") or ""),
          (out.get("restored_compare") or "")[:120])
    check("every tab has somewhere for the button to appear",
          all('class="status"' in (out.get(k) or "") for k in drawn)
          and 'class="status"' in card,
          str([(k, 'class="status"' in (out.get(k) or "")) for k in drawn]
              + [("structure", 'class="status"' in card)]))
    check("each colouring has its own legend",
          all(out["legend_" + k] for k in ("paratope", "flex", "muts"))
          and "Paragraph" in out["legend_paratope"])
    if table["mutations"]["rows"]:
        check("a substitution opens on its candidate's structure",
              table["mutations"]["rows"][0]["cand"] in out.get("sname_after_open", ""))
    check("a selection reaches the conversation, with the panel's status",
          any("TEST_PICK" in line and "AbI panel (loaded" in line
              for line in out["context_after_pick"]))
    check("a result with only structuredContent still draws the table",
          "<table" in out["structured_only"] and first in out["structured_only"])
    check("nothing but ui/initialize is sent before the host answers it",
          out["before_init"] == ["ui/initialize"], str(out["before_init"]))
    check("the page tells the host it is initialized once answered",
          "ui/notifications/initialized" in out["after_init"])
    check("a result passed as the bare CallToolResult draws the table",
          "<table" in out["unwrapped"] and first in out["unwrapped"])
    check("a summary whose candidates is a count is not taken for the table",
          "<table" in out["serialised"] and first in out["serialised"]
          and str(table["counts"]["candidates"]) in out["title_serialised"],
          out["serialised"][:200])
    check("the result the model sees carries no table",
          "candidates" not in json.dumps(result["structuredContent"].get("payload", {}))
          and "payload" not in result["structuredContent"]
          and len(json.dumps(result["structuredContent"])) < 3000,
          f'{len(json.dumps(result["structuredContent"]))} bytes')
    check("a template given only the summary says no table came",
          "no table came" in out["summary_only"], out["summary_only"][:160])
    check("an error while drawing is shown in the panel",
          "hit an error" in out["broken_text"], out["broken_text"][:200])
    check("an error while drawing is reported back",
          any("error" in line for line in out["context_after_error"]))
    check("every report names the panel by its load time",
          all("loaded " in line for line in out["context_after_error"]))

    # The panel's risk colours are the report's, read off both sources: the
    # page is where they could silently drift, since it carries its own copy.
    from abi_report import roles as report_roles
    page_text = (Path(abi_mcp.__file__).resolve().parent
                 / "abi_panel" / "results.html").read_text()
    for category, colour in report_roles.CATEGORY_COLORS.items():
        check(f"the panel draws {category} in the report's colour",
              f'{category}: ["{colour}"' in page_text, colour)
    check("the panel offers every colouring the shaper accepts",
          all(f'id: "{name}"' in page_text for name in panel_results.COLOURINGS),
          str(panel_results.COLOURINGS))

    print()
    if FAILURES:
        print(f"{len(FAILURES)} check(s) failed:")
        for label in FAILURES:
            print(f"  - {label}")
        return 1
    print("all panel page checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
