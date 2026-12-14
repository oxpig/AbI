## The panel

AbI's results have only ever been text in the conversation, or an HTML report
the user has to click open. This adds a panel beside the chat: the run's
candidates, its developability flags, its structures in 3D, its substitutions
and its CSVs, with none of that data passing through the conversation.

A call costs the conversation about **0.7 kB** -- a summary, the page's address
and the candidates carrying a flag that is not green. The page itself, up to
2.3 MB with ten structures, reaches the panel as a resource the host fetches
directly.

### How it reaches the panel

The host was measured rather than assumed, and three of its behaviours decide
the design (`abi_panel/HOST_FINDINGS.md`):

- A page may read exactly one resource: the one its tool declares.
- The host **opens a call's panel, and reads its page, before it sends the
  call** -- so a page built during the call is one call too late.
- `structuredContent` enters the conversation; a text content block does not.

So `show_results` always declares an empty page slot. The host's read of that
slot is **held**, the call builds the run's page and fills it, and the held
read is answered with it ahead of the call's result. A read that no call fills
within 20 s gets the template instead.

### Only what the question needs

`views`, `candidates`, `focus`, `color_by` and `display`. Humatch scores for
two candidates are a 72 kB page with no tabs and no 3D; "why is v26_C amber?"
is the structure coloured by patches beside the flags, focused on that
candidate, full screen. What is left out is never built into the page.

Clicking a row sends it to the model through `ui/update-model-context`, so "and
this one?" can be answered.

A table in the reply is often better than a panel, and `ab-visualize` now says
when: a single Humatch score or one chain's liabilities read as a short table,
cost nothing and stay in the conversation's history. Only `run_tap` opens a
panel of its own, for the patch map.

### Shipping it

`plugin.json` declared no MCP server, so an installed user would have got the
skill and no tool behind it. It now points at `.mcp.json`, which starts
`abi_mcp_launch.sh` under `${CLAUDE_PLUGIN_ROOT:-.}` -- the plugin's directory
when installed, the checkout when the same file is read as project config. The
launcher reads `~/.config/abi/env.sh` for the interpreter `abi_setup.py`
installed into, since JSON cannot source a shell file and a hard-coded path
travels nowhere, and keeps every word on stderr because stdout carries the
protocol.

The host probe that produced the findings (`panel_hello`, `panel_probe`,
`hello.html`) is registered only under `ABI_PANEL_DEBUG=1`, so an install lists
one panel tool and serves one panel page.

### Verified

On screen in a remote Code session: the 3D draws on the first call, the shaped
panels open as asked, full screen works, and a selected row reaches the model.
`tests/mcp_app_check.py` (the server, over a real pipe) and
`tests/panel_page_check.py` (the page's own JavaScript, under node) pass, as
does `claude plugin validate`.

Not verified: a real plugin install from this branch, the TAP panel live, and
the Files tab's download and clipboard buttons, which the host may refuse --
the panel says so when it does.

### Also on this branch

Work from earlier sessions: ANARCII as the default numbering tool, Humatch's
own default first in the V-gene question, `abi_signatures.md` read at the first
tool call rather than at session start, and a "How to Write a Reply" section in
`ab-conduct`. That last one has not yet been tested on a real session.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
