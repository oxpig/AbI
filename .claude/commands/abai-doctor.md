---
description: Diagnose a broken or incomplete AbAI install
---

Diagnose this AbAI installation. Do NOT read `abai_reference.md` or the
phase skills — this is a maintenance task.

```bash
ABAI_ROOT='${CLAUDE_PLUGIN_ROOT}'; ABAI_DATA='${CLAUDE_PLUGIN_DATA}'
case "$ABAI_ROOT" in *CLAUDE_PLUGIN_ROOT*) ABAI_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)";; esac
case "$ABAI_DATA" in *CLAUDE_PLUGIN_DATA*) ABAI_DATA="";; esac
[ -f "$ABAI_ROOT/abai_setup.py" ] || ABAI_ROOT=$(ls -d "$HOME"/.claude/plugins/cache/*/abai/*/ 2>/dev/null | sort -V | tail -1)
[ -n "$ABAI_ROOT" ] && [ -f "$ABAI_ROOT/abai_setup.py" ] || { echo "AbAI: cannot find the code. Reinstall with /plugin install abai@oxpig."; exit 1; }
cd "$ABAI_ROOT" && python3 abai_setup.py --check ${ABAI_DATA:+--env-dir "$ABAI_DATA/venv"}
```

This changes nothing: it reports the environment, every asset, runs the smoke
test, and prints the capability matrix.

Read the output and tell the user, in this order:

1. **What is broken**, if anything, and the one thing most worth fixing first.
2. **The exact command that fixes it.** The usual repairs:
   - weights missing from the venv after a rebuild →
     `PYTHONPATH=. .venv/bin/python -m abai_weights relink` (offline, instant)
   - weights never downloaded →
     `PYTHONPATH=. .venv/bin/python -m abai_weights fetch`
   - LICHEN or OAS missing →
     `PYTHONPATH=. .venv/bin/python -m abai_config fetch`
   - environment missing or wrong variant → `python3 abai_setup.py --extra gpu`
3. **What is missing on purpose.** `humab_models` and `sabbox_image` are
   OPIG-internal and have no public source. Outside OPIG they stay missing;
   say so rather than suggesting a download that cannot work.

If everything passes, say so in one line and stop.
