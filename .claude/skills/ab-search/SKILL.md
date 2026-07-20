---
name: ab-search
description: >-
  Search the OAS antibody repertoire for the sequences most similar to a query,
  using KA-Search. Use when the user asks to find the closest known antibodies to
  a sequence, how similar it is to known antibodies, to find antibodies with a
  similar CDR/CDR3 (relatives), or "search OAS / find similar antibodies /
  nearest neighbours". Explains what KA-Search matches over (whole chain / CDRs /
  CDR3 / custom regions), picks the database, chain, species, and region for the
  question and surfaces those choices to the user, then interprets the identity
  hits. Self-contained standalone task.
---

# Antibody similarity search (KA-Search over OAS)

**What KA-Search does: finds the closest known antibodies to a query and tells you
how similar they are.** It searches Observed Antibody Space (OAS) and returns the
sequences most similar to your query by **sequence identity** over a chosen region.
Every sequence (query and database) is aligned with ANARCI's canonical numbering
(200 fixed positions), so identity is measured position-by-position over exactly
the region you pick — the **whole** variable domain, all **CDRs**, just **CDR3**,
or a **custom** set of IMGT positions. Hits come back sorted by highest Identity,
each carrying the matched sequence plus its OAS metadata (species, study/author,
chain, germline, etc.).

Backend: `execute_run_kasearch` (wraps `kasearch.EasySearch`). CPU-only.

## What you can search for (pick the intent first)

The intent decides the region, and often the species and database. Name it before
running.

- **Closest known antibodies / "how similar is this?"** — search `regions=['whole']`.
  Returns the nearest neighbours across the whole variable domain and their
  Identity. Add `species='Human'` to compare specifically against the human
  repertoire, or leave `species='Any'` to compare across all species.
- **Antibodies with a similar binding loop (relatives)** — search `regions=['cdr3']`
  with `length_matched=[True]`. A high CDR3 identity means a similar binding loop,
  so the hit is a candidate relative. Use `regions=['cdrs']` to match on all CDRs.
- **Repertoire / germline neighbourhood** — `regions=['whole']`, `species='Any'`:
  where this sequence sits across studies and species.

## Choosing the database — READ THIS (the usual reason a search "does nothing")

The wrapper defaults to **`oasdb_tiny`**, which is **10M *human heavy-chain* sequences only**. That default silently breaks most searches:
- **Light-chain query → tiny returns nothing useful** (it holds no light chains). Use `small`/`full` with `chain='Light'`.
- **Looking for non-human matches → tiny can't** (human-only). To find murine/other matches use `species='Mouse'` (etc.) on `small`/`full`.
- **Any real / specific search → tiny is too sparse** to reliably surface a close neighbour.

| Database | Path | Size | Use for |
|---|---|---|---|
| tiny | `/opig-shared/datasets/kasearch/oasdb_tiny_20230111` | 10M (human heavy only) | A quick smoke test on a **human heavy** query only — NOT for real answers. |
| small | `/opig-shared/datasets/kasearch/oasdb_small_20230111` | 86M | **Default for real searches** — good coverage, still fast. |
| full | `/opig-shared/datasets/kasearch/oasdb_20230111` | 2.4B (paper version) | Exhaustive; slower (minutes). Use when small misses or you need the definitive nearest neighbour. |

**Default to `small` for any real search.** Use `tiny` only for a fast sanity check on a human heavy chain.

## Parameters you can choose (surface these to the user)

State your choices in one line before running, and offer to change them.

- **`sequences`** — list of query chains (VH and/or VL). Search one chain type per call.
- **`chain`** — `Heavy` | `Light` | `Any`. Must match what you put in `sequences`.
- **`species`** — `Human` | `Mouse` | `Camel` | `Humanized` | `Any`. Filters which repertoire you compare against.
- **`regions`** — `['whole']` | `['cdrs']` | `['cdr3']` | custom IMGT positions (from the 200 canonical positions). Defines what "similar" means — overall vs binding-loop.
- **`length_matched`** — list of booleans, one per region. `True` restricts hits to the **same region length** as the query — recommended for `cdr3` (a same-length CDR3 identity is far more meaningful).
- **`keep_best_n`** — how many top hits to return (default 10).
- **`database`** — pick per the table above (default `small`).

## How to run

```bash
cd $RUN_DIR && PYTHONPATH=/scratch/fast/ziv/ABagent /scratch/fast/ziv/ABagent/venv/bin/python -c "
from claude_agent import execute_run_kasearch; import json
print(json.dumps(execute_run_kasearch(
    sequences=['<VH or VL>'],
    chain='Heavy',
    species='Any',
    regions=['whole'],
    length_matched=[False],
    keep_best_n=10,
    database='/opig-shared/datasets/kasearch/oasdb_small_20230111',
), indent=2))"
```

Runtime scales with database size (small: seconds–minutes; full: minutes). Long or
bulky searches are worth delegating to an operator; inline a single quick one.

## Interpreting results

- Rows come **sorted by `Identity`** (highest first). `Identity` is the fraction of
  matched positions over the searched region — a `cdr3` Identity and a `whole`
  Identity are not comparable, so always report which region you searched.
- There is no official threshold. Report the top-hit Identity plus a couple of
  neighbours, and their metadata — e.g. "closest OAS antibody is X% identical over
  the whole VH, from <species>/<study>." For `cdr3` searches, a high top-identity
  hit is a candidate relative; a low one means no close match in the searched slice.
- Each hit carries OAS metadata (species, study, germline, chain). Some columns are
  `NaN` (not populated when the data was processed) — expected, not an error. Read
  the actual columns returned rather than assuming names.

## Explain it to the user, then search

This tool has many knobs and a misleading default, so tell the user the plan before
running (one or two lines): that KA-Search finds the closest OAS antibodies by
identity, and the region / database / species / chain you chose and why. If the
intent is ambiguous, or the query is a light chain / non-human (where the tiny
default would fail), confirm with AskUserQuestion — offer database breadth (small
vs full) and region (whole vs cdr3). Then run and interpret.

## Gotchas
- The `tiny` default is human-heavy-only — never use it for light chains or
  non-human searches. Default to `small`.
- Match `chain` to the query chain; search VH and VL in separate calls.
- Use `length_matched=[True]` for `cdr3` searches; a different-length CDR3 is not a
  meaningful match.
- Custom `regions` must be valid canonical IMGT positions (the 200 allowed).
- `local_oas_path` defaults to the shared OPIG mirror (offline, avoids OAS 404s);
  leave it unless you intend to hit the live OAS web service.
