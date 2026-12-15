---
description: Install and verify AbI on this machine
argument-hint: "[--check] [--extra gpu|cpu] [--oas-tier none|tiny|small|full] [--env-dir PATH] [--cache-dir PATH] [--fetch-weights]"
---

Set up AbI for this user. Do NOT read `abi_reference.md`, `abi_signatures.md` or the phase
skills — this is an installation task, not an antibody task.

Setup runs in two steps: first find out where it would install, then
install. Each step starts with the same lines, which find the code.

**Step 1 — where it would install.** Run this; it changes nothing and prints JSON:

```bash
ABI_ROOT='${CLAUDE_PLUGIN_ROOT}'; ABI_DATA='${CLAUDE_PLUGIN_DATA}'
case "$ABI_ROOT" in *CLAUDE_PLUGIN_ROOT*) ABI_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)";; esac
case "$ABI_DATA" in *CLAUDE_PLUGIN_DATA*) ABI_DATA="";; esac
[ -f "$ABI_ROOT/abi_setup.py" ] || ABI_ROOT=$(ls -d "$HOME"/.claude/plugins/cache/*/abi/*/ 2>/dev/null | sort -V | tail -1)
[ -n "$ABI_ROOT" ] && [ -f "$ABI_ROOT/abi_setup.py" ] || { echo "AbI: cannot find the code. Reinstall with /plugin install abi@oxpig."; exit 1; }
cd "$ABI_ROOT" && python3 abi_setup.py --plan ${ABI_DATA:+--default-env-dir} ${ABI_DATA:+"$ABI_DATA/venv"} $ARGUMENTS
```

**Step 2 — ask, only on a first install.** `env.ask` and `cache.ask` say
whether that place still needs choosing. When both are false (a re-run, or an
update), skip straight to step 3 without asking: the earlier choice is reused,
and asking again would invite a second environment nobody needs.

When either is true, ask with the AskUserQuestion tool, one question per
place that needs choosing, in a single call:

- **The environment** (`env`): "Where should AbI install its software? It
  needs about {env.needs_gb} GB." Options: the proposed path, labelled as
  recommended, with its free space in the description (`env.free_gb`); and,
  when `suggestions` lists shared scratch storage, a path under the first of
  those. The user can always type their own path through "Other".
- **The downloads** (`cache`): "Where should AbI keep model weights and
  downloads? About {cache.needs_gb} GB to start." Same options, from `cache`.

`limited_by` says what the free space is: `quota` means the user's own quota
on that folder (CephFS), so call it "left in your quota"; `disk` means the
whole disk.

When `enough_space` is false for a place, do not offer it as recommended: say
it has only {free_gb} GB left and recommend a suggestion instead, or ask the
user for a place with more room. When `limited_by` is `disk` on a cluster,
mention in one short sentence that a home directory may have a quota smaller
than the space shown. On a cluster, also say that both places must be
visible from the compute nodes.
Explain both in plain words: the first is AbI's software, the second is the
AI models it downloads.

**Step 3 — install.** Run the same lines with the answers. Pass `--env-dir`
only when the user chose a place other than the proposed one, and
`--cache-dir` likewise; leave both out to accept the proposals:

```bash
ABI_ROOT='${CLAUDE_PLUGIN_ROOT}'; ABI_DATA='${CLAUDE_PLUGIN_DATA}'
case "$ABI_ROOT" in *CLAUDE_PLUGIN_ROOT*) ABI_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)";; esac
case "$ABI_DATA" in *CLAUDE_PLUGIN_DATA*) ABI_DATA="";; esac
[ -f "$ABI_ROOT/abi_setup.py" ] || ABI_ROOT=$(ls -d "$HOME"/.claude/plugins/cache/*/abi/*/ 2>/dev/null | sort -V | tail -1)
[ -n "$ABI_ROOT" ] && [ -f "$ABI_ROOT/abi_setup.py" ] || { echo "AbI: cannot find the code. Reinstall with /plugin install abi@oxpig."; exit 1; }
cd "$ABI_ROOT" && python3 abi_setup.py ${ABI_DATA:+--default-env-dir} ${ABI_DATA:+"$ABI_DATA/venv"} $ARGUMENTS   # add --env-dir PATH / --cache-dir PATH from step 2
```

Both choices are recorded, so later runs reuse them. To move either one later,
run `/abi:setup --env-dir PATH` or `/abi:setup --cache-dir PATH`. Moving the
downloads moves what is already there. Moving the environment builds a new one
and prints the old one's path and size; offer to delete it, and delete it only
if the user says yes.

Those lines serve both ways of having AbI, with no edit:

- **Cloned repository** — `${CLAUDE_PLUGIN_ROOT}` and `${CLAUDE_PLUGIN_DATA}` are
  not set, so it falls back to the git root and builds `.venv` there.
- **Installed as a plugin** — Claude Code substitutes both paths before you see
  this text. The environment is then built under `${CLAUDE_PLUGIN_DATA}`, which
  survives plugin updates, and **not** under the plugin root, which is replaced
  on every update and would orphan an 8 GB environment.

A first run takes a few minutes: about 1 GB to download for CPU, 4 GB for GPU.
Let it finish rather than interrupting it. Model weights are not part of it:
each tool downloads its own on its first call, so tell the user the first
structure prediction or AntiFold run takes a minute longer, once. On a cluster,
suggest `--fetch-weights` from a login node instead, because compute nodes
often cannot reach the weight servers.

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
  explain it as "your computer has a graphics card AbI can use, so
  structure prediction takes seconds instead of minutes" — not as `cuda=True`.
- If something failed, tell them what to do next in one sentence. Do not paste
  a stack trace unless they ask; say what broke and what you will try.
- End with something they can actually type, such as asking about a sequence
  they have.

Keep the reply short. The matrix is the deliverable, not a narration of each
step.
