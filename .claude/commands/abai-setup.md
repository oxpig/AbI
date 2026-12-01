---
description: Install and verify AbAI on this machine
argument-hint: "[--check] [--extra gpu|cpu] [--oas-tier tiny|small|full|none]"
---

Set up AbAI for this user. Do NOT read `abai_reference.md` or the phase
skills — this is an installation task, not an antibody task.

Run the setup engine, which detects the machine, builds the right environment,
fetches every asset it can, verifies by running real tools, and prints a
capability matrix:

```bash
ABAI_ROOT='${CLAUDE_PLUGIN_ROOT}'; ABAI_DATA='${CLAUDE_PLUGIN_DATA}'
case "$ABAI_ROOT" in *CLAUDE_PLUGIN_ROOT*) ABAI_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)";; esac
case "$ABAI_DATA" in *CLAUDE_PLUGIN_DATA*) ABAI_DATA="";; esac
[ -f "$ABAI_ROOT/abai_setup.py" ] || ABAI_ROOT=$(ls -d "$HOME"/.claude/plugins/cache/*/abai/*/ 2>/dev/null | sort -V | tail -1)
[ -n "$ABAI_ROOT" ] && [ -f "$ABAI_ROOT/abai_setup.py" ] || { echo "AbAI: cannot find the code. Reinstall with /plugin install abai@oxpig."; exit 1; }
cd "$ABAI_ROOT" && python3 abai_setup.py ${ABAI_DATA:+--env-dir "$ABAI_DATA/venv"} $ARGUMENTS
```

That line serves both ways of having AbAI, with no edit:

- **Cloned repository** — `${CLAUDE_PLUGIN_ROOT}` and `${CLAUDE_PLUGIN_DATA}` are
  not set, so it falls back to the git root and builds `.venv` there.
- **Installed as a plugin** — Claude Code substitutes both paths before you see
  this text. The environment is then built under `${CLAUDE_PLUGIN_DATA}`, which
  survives plugin updates, and **not** under the plugin root, which is replaced
  on every update and would orphan an 8 GB environment.

It takes a while on a first run: the environment is several GB and the weights
about 1.5 GB more. Let it finish rather than interrupting it.

Then, from its output:

1. **Say plainly whether setup succeeded**, and which checks failed if any.
2. **Relay the capability matrix** in your own words — especially anything
   unavailable on this machine, and why. A user on a Mac has no GPU and should
   be told model tools take minutes; a user outside OPIG cannot run TAP or
   Hu-mAb and should be told humanization will use Humatch alone.
3. **If a step failed**, diagnose it before suggesting a re-run. Common causes:
   - `uv sync` fails → report the resolver error; do not try pip.
   - A weight download times out → the host may be IPv4-only. On a cluster,
     fetch from a login node, never from a compute node.
   - No GPU detected but the user expects one → they may be on a login node;
     the environment is still correct, only the verification runs on CPU.
4. **Offer one concrete next action**, such as characterizing a sequence they
   already have.

**Assume the user has never programmed and has never heard of GitHub, conda,
CUDA or a virtual environment.** Many people arrive here as biologists who just
opened the app. So:

- Say what happened in ordinary words. "Everything installed and works" beats
  any version number.
- Never leave them holding a term they did not ask for. If a GPU matters,
  explain it as "your computer has a graphics card AbAI can use, so
  structure prediction takes seconds instead of minutes" — not as `cuda=True`.
- If something failed, tell them what to do next in one sentence. Do not paste
  a stack trace unless they ask; say what broke and what you will try.
- End with something they can actually type, such as asking about a sequence
  they have.

Keep the reply short. The matrix is the deliverable, not a narration of each
step.
