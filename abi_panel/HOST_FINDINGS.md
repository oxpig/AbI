# What the panel may and may not do in Claude

Measured on 11 December 2026 against Claude 1.0.0 (desktop app, Code session
on a remote machine, MCP Apps protocol `2026-01-26`), by serving a page that
reports each result on screen. Everything here is observed, not read off the
specification -- on three points the two disagree, and the host wins.

Reproduce it with `panel_hello`; `tests/mcp_app_check.py` covers the server
side of the same ground.

## It renders

A server registered in the session's own `.mcp.json` renders a panel beside
the conversation. SpecDeck registers in the desktop configuration instead and
reports that plugin registration gives a widget without the bridge; that step
is neither possible here (the desktop application cannot start a process on
the remote machine) nor needed.

The handshake works as specified: the page sends `ui/initialize`, gets back
`hostInfo`, `hostCapabilities` and `hostContext`, sends
`ui/notifications/initialized`, and receives the result as
`ui/notifications/tool-result`. Theme and host style variables arrive and are
worth using -- the panel takes the application's own font and background.

Host capabilities: `openLinks`, `updateModelContext`, `message`,
`serverResources`, `logging`, `sandbox`. Note what is absent: `serverTools`.

## Three things the specification promises and this host does not do

**The page may not call tools.** `tools/call` is refused with "Couldn't run
that from the widget here", for an app-only tool and a model-visible one
alike, so it is a blanket refusal rather than a visibility rule. The MCP Apps
pattern of loading bulk through a tool only the app can see is unavailable.

**`serverResources` does not mean the page may read resources.** It may read
exactly one: its own, the URI named in the tool's `_meta.ui.resourceUri`.
Every other read fails with `read_failed` -- another `ui://` resource that is
not a page, and `abi://` resources this server has served for a year.

**`structuredContent` reaches the model and the text block does not.** The
specification says the opposite, that `structuredContent` is not added to
model context. 40 kB of filler sent that way arrived in the conversation
whole, with no truncation. So:

- nothing bulky may go in `structuredContent` -- a PDB there is a PDB in the
  context window, which is what the panel exists to avoid;
- a client that cannot render the page still needs the text block, so keep
  writing it, but do not rely on the model seeing it here.

The host also declares no MCP Apps capability at all in `initialize`
(`capabilities.extensions` has no `io.modelcontextprotocol/ui`) and then
renders the panel regardless. **Never gate the panel tools on that
declaration**; it would switch the panel off on the one host where it works.

## What follows for the panel's data

One route survives: put the data in the page. The host fetches a `ui://`
resource itself, so its contents never pass through the conversation -- the
same property the `SendUserFile(display="render")` reports already rely on,
and `abi_report` already inlines PDBs and residue tables exactly this way.
A run's panel is therefore its own page, built from that run's data, served
under its own URI, with only a short summary in the tool result.

The cost is that everything is built up front, so the existing structure caps
(`--max-structures`, 25 for patches and 40 for candidates) matter as much here
as they do for the reports, and for the same reason.

## Edit the page, restart the server

The URI carries a hash of the page's contents (`_ui_uri`), because the host
caches a page against its URI and would otherwise keep showing the version it
first saw. The hash is computed when the server starts, so **a page edit is
only visible after the server restarts** -- `/mcp` then Reconnect, or a new
session. Two rounds of this spike were spent looking at a cached page.
