---
description: Install and verify ABagent on this machine
argument-hint: "[--check] [--extra gpu|cpu] [--oas-tier tiny|small|full|none]"
---

Set up ABagent for this user. Do NOT read `abagent_reference.md` or the phase
skills — this is an installation task, not an antibody task.

Run the setup engine, which detects the machine, builds the right environment,
fetches every asset it can, verifies by running real tools, and prints a
capability matrix:

```bash
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)" && python3 abai_setup.py $ARGUMENTS
```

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

Keep the reply short. The matrix is the deliverable, not a narration of each
step.
