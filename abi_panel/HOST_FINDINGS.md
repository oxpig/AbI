# What the panel may and may not do in Claude

Measured on 11 December 2026 against Claude 1.0.0 (desktop app, Code session
on a remote machine, MCP Apps protocol `2026-01-26`), by serving a page that
reports each result on screen. Everything here is observed, not read off the
specification -- on three points the two disagree, and the host wins.

Reproduce it with `panel_hello`, which is registered only under
`ABI_PANEL_DEBUG=1` -- the probe is of no use to anyone running AbI, so an
install does not carry it. `tests/mcp_app_check.py` covers the server side of
the same ground, and sets the flag itself.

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

## How a run's own page reaches the panel (12 December 2026)

Measured with `ABI_MCP_TRACE` and the panel's own load-time report, and
confirmed on screen with the 3D view drawn on the first try:

- The host opens a call's panel, and reads its page, **before it sends the
  call**: the read of the declared page arrived at 11:33:20.296, the
  `tools/call` at 11:33:21.551. A page changed during the call is one call
  late, and a page declared during the call shows only when an older panel is
  redrawn (on reconnect, or scrolled back into view).
- So `show_results` always declares an empty slot,
  `ui://abi/run-<process token>-<n>.html`. The host's read of it is **held**;
  the call builds the run's page (every structure and the 3D library), fills
  the slot, answers the held read with it ahead of the call's result, and
  declares the next slot with `notifications/tools/list_changed`. A read no
  call fills within 20 s gets the template.
- The page reaches the panel as a resource and never enters the
  conversation, so it has no size budget: 2.1 MB for ten structures. The
  result keeps to what the model needs, about 0.5 kB.

## Display modes and selection (12 December 2026)

- `hostContext.availableDisplayModes` is `["inline", "fullscreen"]`. There is
  no `pip`, so a panel cannot float in view while the conversation scrolls.
  `ui/request-display-mode` with `fullscreen` works and is answered with the
  mode; `inline` brings it back. The panel offers only what the host lists.
- A row selected in the panel reaches the model through
  `ui/update-model-context`, read with `read_widget_context`: confirmed with a
  row of a run's CSV selected in the Files tab.

## The host stopped reading the page (14 December 2026)

Measured by recording every JSON-RPC line both ways through a wrapper around
the server, on a session connected to Pegasus over SSH. One `show_results`
call produced, from the host:

```
server/discover
initialize
notifications/initialized
tools/list
resources/list
tools/call
```

**No `resources/read`, at any point.** The server built the run's page,
declared its address and held the slot; nothing ever asked for it. The panel
is blank for that reason alone, and no change to the page or the payload can
affect it.

`initialize` carried `capabilities: {roots, elicitation}` and
`clientInfo.name: claude-code`, protocol `2025-11-25`. That matches the
earlier finding that this host declares no MCP Apps extension -- but it used
to read the page regardless, and now does not.

The session's MCP dialog listed two servers named `abi`: one `SSH host ·
Project` (in use) and one `This computer · App` (shadowed, "pegasus's own is
used"). The likeliest reading is that panels are rendered only for a server
running on the user's own computer, and this connection is the remote one.
Not proven: it would need a session whose `abi` runs locally.

What this rules out, each tested on this machine and each clean: the panel
branch's own code (`main` behaves identically), the `sh` launcher (the older
direct-`python` config behaves identically), and the missing capability
declaration (absent in the logs of every connection since 11 December,
including those where the panel drew).

## Why it stopped: two servers with the same name (15 December 2026)

The panel came back the moment the project's server was renamed. Nothing
else changed -- same code, same launcher, same machine, same session.

From 11 December a second MCP entry named `abi` existed in the desktop
application's own configuration, added while testing whether a connection
started from the user's computer would render. From then the application
knew two servers by the one name: the project's, over SSH, which was the one
running, and the desktop one, shadowed and never started. The session's MCP
dialog showed both, and said the project's was in use.

Tool calls kept working, because they are routed over the live connection.
The panel did not, because the page is fetched by name: the host asked the
shadowed entry for the resource, got nothing, and drew an empty panel. That
is why no `resources/read` ever reached the running server, and why reverting
the panel's code, the launcher and the whole repository to the day it worked
changed nothing -- none of them was ever the cause.

Renaming the project's server removed the collision, and the first
`show_results` after reconnecting drew the panel. The lasting fix is the
other way round: delete the duplicate from the desktop configuration and
leave the project's server named `abi`, so a checkout's tool names are the
same for everyone.

**So: never register a second MCP server under a name the session already
uses.** If a panel goes blank while the tools still answer, look for a
duplicate name before looking at the code.

## The checkout's server is named `abi-dev`, on purpose

An installed plugin registers its server as `abi`. A checkout that also
called itself `abi` gave the application two servers of one name, and the
panel went blank -- measured twice, in two sessions, with no `resources/read`
reaching the running server at all. Renaming either one brings the panel
straight back.

So the checkout's `.mcp.json` names its server `abi-dev`. Anyone who clones
this repository while the plugin is installed gets both, and neither hides
the other. Its tools appear as `mcp__abi-dev__*`; nothing else changes,
since the skills call the Python backends directly and never go through a
tool name.
