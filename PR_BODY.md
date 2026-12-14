Two changes. Version on the branch is 0.8.27; `main` is 0.8.21.

## Read the tool signatures when a tool is called, not at session start

Every session read `abi_reference.md` whole before answering a word: 34 KB, of
which 17 KB was the signature block for all 20 tools. A session that runs two
tools paid for the other eighteen, every time.

The signatures move to `abi_signatures.md` unchanged, and `ab-conduct` now says
to read that file before the first tool call, once the plan names the tools.

**Session start drops from 50 KB to 34 KB of mandatory reading** (~13k → ~8.5k
tokens).

Safe to defer because the signatures are inert: the arguments cannot be guessed,
so a tool that gets called is a tool whose signature was read. The spine stays in
`abi_reference.md` for the opposite reason — an agent that has not read it can
still walk a campaign, just without stopping at the phase checkpoints.

Operators and the three one-shot commands exclude the new file as well; they were
already told not to read the reference. `abi_mcp.py` serves it as a second
resource, `abi://signatures`.

## Number with ANARCII, not ANARCI

ANARCII has been installed since 2.0.5 and **no skill ever called it**. The only
pointer was a "WHICH TO USE" line in the signatures, so it ran only if the model
happened to read that note and decide for itself.

That left two holes. A nanobody pasted into `ab-characterize` went to v1, which
numbers it as a conventional H and names a confident human IGHV3-23 germline —
measured on a camelid VHH. And `ab-opt-validate` stops the campaign on
`is_antibody=false`, which for a truncated or engineered scaffold means v1 could
not align it, not that it is not an antibody.

`anarcii_number` is now the default in both skills. It returns no `species` and
no `germlines`, so `anarci_number` stays for those two fields: in
`ab-characterize`, which reports both, and anywhere the user asks. Nothing
downstream read them — Humatch's own `classify` supplies the V-gene families — so
Step 1 drops them, and `species` leaves the `gates.validate` object.

Net effect on the skills: 23 lines added, 24 removed.

### Measured

```
anarci_number                   0.72s
anarcii_number                 14.0s    first call in a process
anarcii_number                  7.7s    second call, same process
anarcii_number, mode="speed"    4.4s
```

About 6 s of the 14 is loading the model, and every agent tool call is a fresh
Python process, so that 6 s is paid every time. The wrapper has no batch
parameter. On a conventional pair the CDRs come out identical to v1's; ANARCII
earns its time on single-domain, truncated and engineered input, and on
`sequence_quality`, which v1 returned `null` for on both chains it numbered
without comment.

`mode="speed"` returned identical CDRs on all five test cases at a third of the
time, with a lower `score`. Not changed here — it is a different model and that
is a separate decision.

### Checked

Both STOP paths are unchanged in either tool: an IgG1 Fc fragment is
`is_antibody=false`, and a TCR beta chain is `chain_type B`. So cases 1 and 2 of
the baseline benchmark still hold.

`tests/baseline_benchmark_prompts.md` still names `anarci_number` in the
expected-tool column for 14 cases. That file is a record of a benchmark that
already ran, not a spec, so it is left alone; it is what to update if the
benchmark is re-run.

**Not verified:** that a live session routes to `anarcii_number`. That is model
behaviour, not code, and needs a fresh session on this branch — the prompt for it
is the `ab-characterize` case in `tests/skill_check_prompts.md`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
