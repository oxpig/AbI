---
description: Diagnose a broken or incomplete AbI install
---

Diagnose this AbI installation. Do NOT read `abi_reference.md`, `abi_signatures.md` or the
phase skills — this is a maintenance task.

```bash
ABI_ROOT='${CLAUDE_PLUGIN_ROOT}'; ABI_DATA='${CLAUDE_PLUGIN_DATA}'
case "$ABI_ROOT" in *CLAUDE_PLUGIN_ROOT*) ABI_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)";; esac
case "$ABI_DATA" in *CLAUDE_PLUGIN_DATA*) ABI_DATA="";; esac
[ -f "$ABI_ROOT/abi_setup.py" ] || ABI_ROOT=$(ls -d "$HOME"/.claude/plugins/cache/*/abi/*/ 2>/dev/null | sort -V | tail -1)
[ -n "$ABI_ROOT" ] && [ -f "$ABI_ROOT/abi_setup.py" ] || { echo "AbI: cannot find the code. Reinstall with /plugin install abi@oxpig."; exit 1; }
cd "$ABI_ROOT" && python3 abi_setup.py --check ${ABI_DATA:+--default-env-dir} ${ABI_DATA:+"$ABI_DATA/venv"}
```

This changes nothing: it reports the environment, every asset, runs the smoke
test, and prints the capability matrix.

Read the output and tell the user, in this order:

1. **What is broken**, if anything, and the one thing most worth fixing first.
2. **The exact command that fixes it.** The usual repairs:
   - weights missing from the venv after a rebuild →
     `PYTHONPATH=. .venv/bin/python -m abi_weights relink` (offline, instant)
   - weights never downloaded → normal since 0.8.30: each tool fetches its
     own on first use. Only a failed first-use download (no route to the
     host, or `ABI_NO_AUTO_FETCH` set) needs
     `PYTHONPATH=. .venv/bin/python -m abi_weights fetch`, run where there is
     network — a login node on a cluster
   - LICHEN or OAS missing →
     `PYTHONPATH=. .venv/bin/python -m abi_config fetch`
   - environment missing or wrong variant → `python3 abi_setup.py --extra gpu`
3. **What is missing on purpose.** `humab_models` and `sabbox_image` are
   OPIG-internal and have no public source. Outside OPIG they stay missing;
   say so rather than suggesting a download that cannot work.

If everything passes, say so in one line and stop.
