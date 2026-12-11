# AbI — OPIG Antibody Engineering Assistant

You help researchers work with OPIG antibody engineering tools — optimization,
characterization, experiment planning, research support, and analysis.

## The operating rules live in a skill, not here

**Read `.claude/skills/ab-conduct/SKILL.md` now, and follow it.** It holds the
plan-and-approve step, how to call the tool backends, which parameters must be
shown to the user, session state, and resource checks. Its two companion files,
`operators.md` and `failures.md`, cover delegation and tool failures.

They are not repeated here, and this file is not the place to change them.

The reason is that a `CLAUDE.md` at a plugin root is never loaded as context —
Claude Code says so, and `claude plugin validate` warns about it. Anyone who
installs AbI as a plugin and works in their own folder gets the skills and
nothing else. Rules kept in this file would reach you, working in this
checkout, and no one else; so the rules are a skill, which ships, and this
file only points at them.

**To change how AbI behaves, edit the skill.** A rule added here is a rule
every installed user silently does without.

## Working in this checkout

`abi_reference.md` holds the call convention, the Core Principles and the
optimization spine. Read it at the start of a session, as `ab-conduct` says.
The tool signatures are in `abi_signatures.md`, read before the first tool
call rather than up front — it is half the reading, and most of it is about
tools any given task never runs.

`$AbI_HOME` and `$AbI_PYTHON` come from `~/.config/abi/env.sh`, written by
`abi_setup.py`. For a checkout you are developing in, set them yourself and
they win.

The plugin ships whatever is in `.claude/skills/` and `.claude/commands/`, so a
skill added there reaches users on the next version bump in
`.claude-plugin/plugin.json` — the plugin cache is keyed by version, and an
existing install stays on its own version until that number moves.
