## Start the plugin's server from any folder

### The problem
For anyone who installed AbI as a plugin, the server behind the tools and the panel failed to connect unless the session was working inside the plugin's own folder:

```
plugin:abi:abi: sh ./abi_mcp_launch.sh - ✘ Failed to connect
```

`.mcp.json` served two contexts, the checkout and the plugin, so it wrote the launcher's path as:

```json
"args": ["${CLAUDE_PLUGIN_ROOT:-.}/abi_mcp_launch.sh"]
```

Claude Code substitutes `${CLAUDE_PLUGIN_ROOT}` only in its plain form. With a `:-` default, Claude Code expands it as an ordinary environment variable. That variable is unset, so the path became `./abi_mcp_launch.sh`, relative to whatever folder the session was in. No one works inside the plugin cache, so the server never started there.

### The fix
Each context gets its own definition:
- **Plugin:** `.claude-plugin/plugin.json` defines the server inline, with the plain `${CLAUDE_PLUGIN_ROOT}/abi_mcp_launch.sh`. Claude Code substitutes the plugin's install path.
- **Checkout:** `.mcp.json` names `./abi_mcp_launch.sh`. A project server runs from the repository root.

The launcher itself is unchanged. It already finds its own folder and reads `env.sh`.

Version bump: 0.8.35.

### Verified
| | From another folder | From inside the checkout |
|---|---|---|
| Before (main) | ✘ Failed to connect | ✔ |
| This branch loaded as a plugin (`--plugin-dir`) | ✔ Connected | n/a |
| This branch as a checkout (`.mcp.json`) | n/a | ✔ resolves to `./abi_mcp_launch.sh` |

- The plugin registers the server only once, from `plugin.json`, with no second copy from `.mcp.json`.
- `claude plugin validate` passes. The only warning is the existing one about `CLAUDE.md`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
