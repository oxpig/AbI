---
description: Diagnose a broken or incomplete ABagent install
---

Diagnose this ABagent installation. Do NOT read `abagent_reference.md` or the
phase skills — this is a maintenance task.

```bash
ABAI_ROOT="${CLAUDE_PLUGIN_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"; ABAI_ENV="${CLAUDE_PLUGIN_DATA:+${CLAUDE_PLUGIN_DATA}/venv}"; cd "$ABAI_ROOT" && python3 abai_setup.py --check ${ABAI_ENV:+--env-dir "$ABAI_ENV"}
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
