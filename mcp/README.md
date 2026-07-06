# OPIG Antibody Tools — MCP server

A standalone [MCP](https://modelcontextprotocol.io) server that exposes the OPIG
antibody-engineering tools to any MCP-capable LLM agent.

**Key property:** this server runs **no antibody tools itself**. Every tool is a
thin HTTP wrapper that calls an OPIG **web service**. So it needs **no GPU, no
model weights, no `anarci`/`torch`, and no local env** — only `mcp` + `httpx`.
It is also **not Claude-specific**: any MCP client (Claude, or anything else)
can connect to it.

```
mcp/
├── server.py        # the MCP server: one tool per OPIG capability (edit rarely)
├── endpoints.py     # OPIG URL config + HTTP adapter  ← EDIT THIS to wire it up
├── requirements.txt
└── README.md
```

## Quick start

```bash
pip install -r requirements.txt

# point it at your OPIG tool API, then run it
export OPIG_BASE_URL=https://your.opig.api
export OPIG_API_KEY=...            # optional, if the OPIG services need auth

# local / dev: stdio transport (for an MCP client on the same machine)
python server.py

# hosted: HTTP transport (for a remote agent, e.g. your webserver's agent)
MCP_TRANSPORT=streamable-http python server.py
```

## Wiring it to the real OPIG endpoints

Everything you need to change is in **`endpoints.py`**:

1. Set `OPIG_BASE_URL` (env var) to the root of your OPIG tool API.
2. In `ENDPOINTS`, replace each `"/CHANGE-ME/..."` path with the real path for
   that tool. Set a tool to `None` to disable it until its endpoint exists — the
   server then reports it as unavailable instead of calling a bad URL.
3. If a service expects a different request/response shape than the default
   (POST JSON in → JSON out), override `build_payload()` / `parse_response()`
   for that tool.

The default contract per tool is: **POST** to `OPIG_BASE_URL + path` with a JSON
body of the (non-null) arguments, expecting a JSON object back.

## Tools exposed

Validation/annotation: `anarci_number`, `run_scalop`, `check_liabilities`,
`suggest_liability_fixes`, `mutate_sequence`
Humanness: `humatch_classify`, `humatch_humanise`
Developability: `run_tap`
Structure/paratope: `predict_structure`, `run_paragraph`, `run_space2`,
`run_itsflexible`
Design/diversity: `run_antifold`, `ablang_restore`, `ablang2_score`,
`run_lichen`, `run_piggen`
Search: `run_kasearch`

Signatures mirror the documented OPIG tools (see `../abagent_reference.md`).

## ⚠️ Open items before this is production-ready

These are the things I could **not** decide without the real OPIG services:

1. **Endpoint URLs are placeholders.** Nothing works until `ENDPOINTS` in
   `endpoints.py` points at real services. Provide the URLs (or the OPIG API
   docs) and they can be filled in.
2. **"Webpage" must mean "callable API."** Each OPIG tool needs to accept a
   programmatic request and return data. An interactive HTML form is not enough
   — confirm each one has a real endpoint.
3. **Structure tools pass files.** `predict_structure` returns a PDB and
   `run_antifold` / `run_paragraph` / `run_space2` / `run_itsflexible` consume
   one. Over HTTP you cannot pass a local file path — the OPIG services must
   accept either PDB **content** or a **job/structure id** returned by the
   prediction endpoint. Decide that contract and adjust `build_payload()`
   accordingly; the current `pdb_file: str` param is a placeholder for whichever
   reference the services use.
4. **Batch limits.** `run_tap` / `predict_structure` accept lists; web services
   often rate-limit or cap batch size. Confirm the OPIG services tolerate the
   batch sizes your agent will send.
5. **Auth & rate limiting** for the hosted case (who may call the server, and
   how OPIG throttles you) are not handled here.
