Fix three problems found verifying 0.8.30 after merge

I tested merged 0.8.30 end to end: a fresh clone, a plugin install from GitHub, the MCP server, and an upgrade of an install built at 0.8.28. Three problems showed up that the pre-merge tests missed.

### 1. A first-use download broke the MCP session
AbLang and AbLang2 unpack their weights with `tar -zxvf` in a child process. Its file listing went straight to file descriptor 1, which carries the JSON-RPC stream, and `contextlib.redirect_stdout` doesn't catch child processes. LICHEN loading AbLang2 internally triggers the same thing. Before 0.8.30 downloads only ran during setup, so this never surfaced.

**Fix:** `abi_mcp` and `abi_cli` point fd 1 at stderr at the OS level (`os.dup2`) for the whole tool call, and the downloads themselves are wrapped the same way.

### 2. LICHEN left AbLang2's weights in site-packages
LICHEN downloaded the AbLang2 weights into site-packages, where the next `uv sync` deletes them.

**Fix:** `_load_lichen` calls `_ensure_weights("ablang2-paired")` first, and `ensure()` moves any weights a package fetched by itself into the cache.

### 3. Upgrading an existing CPU install broke TensorFlow
0.8.29 installed both `tensorflow` and `tensorflow-cpu`, which share the `tensorflow/` directory. 0.8.30 drops `tensorflow`, and uninstalling it deleted 12,067 of `tensorflow-cpu`'s 12,075 files and damaged `tensorboard` as well. Humatch and LICHEN then fail with `module 'tensorflow' has no attribute 'config'`.

**Fix:** after every sync, setup checks each installed package against its `RECORD` and reinstalls any package with missing files. The weight directories are excluded, so a reinstall can't write placeholders over real weights. `--check` reports this damage too. **CPU installs already broken by 0.8.30 are repaired by running setup again.**

### Verified
- Fresh clone of 0.8.30: setup in 29 s, checks pass, `uv.lock` untouched.
- Plugin install from GitHub: the environment goes under the plugin data directory, and `env.sh` is correct.
- TAP first use via `abi_cli`: downloads the ABodyBuilder2 weights, and stdout stays valid JSON.
- MCP server: first-use `run_lichen`, `ablang2_score` and `ablang_restore`, each with weights absent. The protocol stays clean, and every weight ends up cached and linked.
- Install built at 0.8.28, upgraded to this branch: setup detects `tensorboard` and `tensorflow-cpu` as damaged and repairs them in 7 s. The regression goes from 5/7 to 7/7, and all five weights are kept.
- `damaged_packages()` reports nothing on two healthy environments.
- Regression 7/7 on the plugin install.

**Not tested:** a machine with a working GPU. GPU environments are not affected by problem 3, because they never had `tensorflow-cpu`.

Also: the marketplace description no longer says setup fetches the weights. Bump to 0.8.31.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
