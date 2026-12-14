## Shorten setup: weights on first use, quick check, locked install

A fresh CPU install took about 4 minutes on a fast connection (32 s packages, 63 s weights, 159 s first-run checks). It now takes **33 s**. The same `abi_setup.py` runs behind `/abi:setup`, so plugin users get this on the bump to 0.8.30.

### What changes
- **Weights download on first use, not at setup.** `predict_structure`, `run_tap`, AntiFold, AbLang and LICHEN fetch their own on their first call (once, into the existing cache). A 5-second reachability probe runs first, so a node with no route out fails fast instead of timing out. A per-asset file lock stops concurrent calls from downloading the same weights twice. `ABI_NO_AUTO_FETCH=1` or `"auto_fetch": false` turns it off. `--fetch-weights` keeps the old up-front download, for clusters (run it on a login node).
- **Quick post-install check.** It covers numbering, liabilities and torch. TensorFlow and a structure prediction move to `--check`, which never downloads.
- **Locked install.** `uv sync --locked`, and `uv.lock` is regenerated: it still named the project `abagent`, so every install re-resolved it.
- **No duplicate TensorFlow on CPU.** Humatch's metadata is restated without `tensorflow`/`ipykernel` (same mechanism as antifold), so the CPU extra stops downloading the 621 MB full wheel on top of `tensorflow-cpu`. The download drops from ~1.6 GB to ~1 GB. Humatch gave the same scores in the trimmed env on one VH/VL pair.

### Bugs found while testing
- ImmuneBuilder ships zero-byte placeholders named like its weights, and `exists()` counted them as present. As a result, `ABI_NO_AUTO_FETCH` was bypassed and ABodyBuilder2 downloaded into uv's hard-linked cache files. Weight checks now require non-empty files, and placeholders are deleted before a download.
- AntiFold's download path puts a `pathlib.Path` on `sys.path`, so a later `import tensorflow` in the same process fails (`argument of type 'PosixPath' is not iterable`). It never showed while weights were fetched in a setup subprocess. Entries are coerced to `str` after a download.
- `abi_cli` now redirects tool output to stderr, so stdout stays pure JSON as its docstring promises.

### Tested
- Fresh `python3 abi_setup.py` in an isolated HOME and cold uv cache, CPU: 33 s, checks pass.
- `--check` (full): 5/5 pass.
- First-use `predict_structure` via `abi_cli`: downloads, links into the cache, stdout is valid JSON. With `ABI_NO_AUTO_FETCH=1`: clear error in 0.3 s.
- `tests/regression_check.py` with downloads happening mid-run: 7/7 after the sys.path fix.
- Two concurrent `ensure()` calls for the same weights: both succeed, one download.

**Not tested:** a machine with a working GPU, the live MCP server path, TAP's first-use path (it uses the same `ensure` as `predict_structure`), macOS.

### Note
`abi-panel` carries an unmerged bump to 0.8.29. This PR uses 0.8.30, so whichever merges second needs another bump.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
