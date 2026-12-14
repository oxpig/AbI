## Fix weight links that dangle after the AbAI → AbI rename, and the stale uv.lock

Two problems on main, both breaking real use.

### 1. `predict_structure` fails with `FileNotFoundError` on installs older than the rename

Installs made before the AbAI → AbI rename have their weight links pointing at `~/.cache/abai/weights/…`. The current cache root is `~/.cache/abi`. `ensure()` saw "weights present but not linked to our cache" and called `_relocate()`. For a link, that function:

- deleted the link without moving what it pointed at;
- linked to `~/.cache/abi/weights/<name>`, a folder that did not exist.

The link dangled. ImmuneBuilder then downloads with a bare `open(path, "wb")` and does not create the folder, so the lazy download and `abi_weights fetch` both failed with `FileNotFoundError`. The other four weight sets would have broken the same way on their first use.

Fix, in `abi_weights.py`:
- **`_relocate`:** when the link points at a complete copy elsewhere, it moves that copy into the cache before relinking. It also creates the cache folder before linking, so it never leaves a dangling link.
- **`_adopt_legacy`:** `ensure` and `fetch` take over weights already in the old `abai` cache (offline) instead of downloading them again.
- **`fetch`:** before a download, a link at the package location is replaced with a real folder, so a package that writes there without creating the folder still works. `_relocate` then moves it into the cache.

### 2. `uv sync --locked` fails on main

PR #40 bumped the version to 0.8.33 without updating `uv.lock`, which still records 0.8.32. Setup runs `uv sync --locked`, which refuses a stale lock, so every fresh install and every upgrade to 0.8.33 fails. I updated the lockfile; the only change is the project's own version line.

Version bump: 0.8.34.

### Verified
- The code on main reproduces the bug in a simulated layout: it reports success, leaves a dangling link, and the next call fails. With the fix, four layouts all pass:
  - a link to a cache folder that doesn't exist;
  - a link to the old cache;
  - a dangling link with no weights anywhere;
  - zero-byte placeholders.
- **The real install where it failed:** all 5 weight sets moved from `abai` to `abi` with no re-download, then every tool was called over MCP. All passed except Hu-mAb, whose SAbBox image is OPIG-internal and not on this machine.
- **Fresh install from this branch, isolated HOME:** setup passes. The first `predict_structure` downloads the weights and passes in 138 s; the second takes 37 s. KA-Search (tiny tier), LICHEN and `mutate_sequence` pass.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
