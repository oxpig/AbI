---
name: ab-search
description: >-
  Search the OAS antibody repertoire for the sequences most similar to a query,
  using KA-Search. Use when the user asks to find the closest known antibodies to
  a sequence, how similar it is to known antibodies, to find relatives with a
  similar CDR/CDR3, or "search OAS / find similar antibodies / nearest
  neighbours". ASKS the user for the search parameters first (what to find,
  database breadth, species) rather than assuming defaults, then runs the search
  and interprets the identity hits. Self-contained standalone task.
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Antibody similarity search (KA-Search over OAS)

**Before the first tool call in this skill**, load the paths — a session
started in the user's own folder does not otherwise know where AbI lives,
and this is the only line that works for both a cloned repository and a plugin
install:

```bash
. ~/.config/abi/env.sh      # sets $AbI_HOME and $AbI_PYTHON
```

If that file is missing, AbI has not been set up on this machine: say so
and point at `/abi-setup` rather than guessing a path.


**What KA-Search does: finds the closest known antibodies to a query and tells you
how similar they are.** It searches Observed Antibody Space (OAS) and returns the
sequences most similar to your query by **sequence identity** over a chosen region.
Every sequence is aligned with ANARCI's canonical numbering (200 fixed positions),
so identity is measured position-by-position over exactly the region you pick — the
**whole** variable domain, all **CDRs**, just **CDR3**, or a **custom** set of IMGT
positions. Hits come back sorted by highest Identity, each carrying the matched
sequence plus its OAS metadata (species, study/author, chain, germline, …).

Backend: `execute_run_kasearch` (wraps `kasearch.EasySearch`). CPU-only.

## FIRST — ask the user what they want (before running any search)

The right settings depend entirely on what the user is trying to learn, and the
tool's default database is misleading. **Do NOT pick parameters silently and then
justify them afterwards.** Ask first, with **AskUserQuestion** (one call), offering
the options with a recommended default marked, and let the user choose. Skip only
the questions the user already answered in their request.

Ask (one AskUserQuestion call):

1. **What are you trying to find?** (header `Goal`)
   - Closest overall matches — whole-domain identity *(Recommended)*
   - Antibodies with a similar CDR3 / binding loop (relatives)
   - Repertoire / origin context across species

2. **Which database?** (header `Database`)
   - `small` — 86M sequences, good coverage, fast *(Recommended)*
   - `full` — 2.4B sequences, definitive but minutes-slow
   - `tiny` — 10M **human heavy only**; a quick smoke test on a human heavy chain

3. **Restrict to a species, or search all?** (header `Species`)
   - `Any` — show all origins, including murine relatives *(Recommended when the
     question is about origin / relatives)*
   - `Human`
   - `Mouse`
   - (Other — Camel / Humanized)

Map the answers into the tool parameters:
- **Goal → `regions`:** closest → `['whole']`; relatives → `['cdr3']` with
  `length_matched=[True]`; repertoire → `['whole']`.
- **Database → path** (see table below).
- **Species → `allowed_species`.**
- **`chain`** is set from the input, not asked: a VH → `Heavy`, a VL → `Light`
  (search one chain per call).
- **`keep_best_n`** defaults to 10 unless the user wants more.

Only after the user has answered, state the final one-line plan and run.

## Database options (context for the question above)

| Database | Path (under `$KASEARCH_DB`'s parent, or the OPIG mirror) | Size | Notes |
|---|---|---|---|
| tiny | `/opig-shared/datasets/kasearch/oasdb_tiny_20230111` | 10M (human heavy only) | Too thin for a real search, and has no light chains or non-human sequences — offer only for a quick human-heavy check. |
| small | `/opig-shared/datasets/kasearch/oasdb_small_20230111` | 86M | The sensible default for real searches. |
| full | `/opig-shared/datasets/kasearch/oasdb_20230111` | 2.4B | Exhaustive; minutes-slow. If a whole-domain top hit comes back weaker than expected, this is the escalation. |

Note the tiny default's limits when you present the options — don't just silently
override it.

Paths above are the shared OPIG mirrors, which are also the fallback defaults. A
user outside OPIG sets `KASEARCH_DB` to their own pre-aligned OAS directory (see
*Required data and model weights* in `README.md`); if it is missing, the tool says
which variable to set.

**`/abi:setup` does not download OAS.** Outside OPIG, where the mirrors are not
on disk, the first search on a fresh install has nothing to read. Say so before
asking which tier the user wants, since the answer costs a download, not just
runtime:

```bash
. ~/.config/abi/env.sh && "$AbI_PYTHON" -m abi_config fetch kasearch_db --tier small
```

`small` is 2.8 GB and `full` is 63 GB, so confirm the tier before fetching it.

## Region options (context for "Goal")

- `['whole']` — overall similarity across the variable domain.
- `['cdrs']` / `['cdr3']` — similarity of the binding loops; for `cdr3` use
  `length_matched=[True]` (a different-length CDR3 is not a meaningful match).
- custom IMGT positions — a user-defined region (must be valid canonical positions).

## How to run

```bash
cd "$RUN_DIR" && PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -c "
from claude_agent import execute_run_kasearch; import json
print(json.dumps(execute_run_kasearch(
    sequences=['<VH or VL>'],
    chain='Heavy',
    species='<from the user>',
    regions=['<from the user>'],
    length_matched=[False],
    keep_best_n=10,
    database='<from the user>',
), indent=2))"
```

Runtime scales with database size (small: seconds–minutes; full: minutes). Long or
bulky searches are worth delegating to an operator.

## Interpreting results

- Rows come **sorted by `Identity`** (highest first) — the fraction of matched
  positions over the searched region. A `cdr3` Identity and a `whole` Identity are
  not comparable, so always report which region was searched.
- Report the top-hit Identity plus a couple of neighbours and their metadata —
  e.g. "closest OAS antibody is X% identical over the whole VH, from
  <species>/<study>." For `cdr3` searches, a high top hit is a candidate relative;
  a low one means no close match in the searched slice.
- Each hit carries OAS metadata (species, study, germline, chain); some columns are
  `NaN` (not populated when the data was processed) — expected, not an error. Read
  the actual columns returned rather than assuming names.
- If a whole-domain top hit is weaker than the user hoped and they searched `small`,
  offer the `full` database as the definitive follow-up.

## Gotchas
- Ask the params first — never run on the tiny default silently.
- Match `chain` to the query chain; search VH and VL in separate calls.
- `length_matched=[True]` for `cdr3` searches.
- Custom `regions` must be valid canonical IMGT positions (the 200 allowed).
- `local_oas_path` defaults to the shared OPIG mirror (offline, avoids OAS 404s);
  leave it unless you intend to hit the live OAS web service.
