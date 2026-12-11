# Delegating to operators

## Multi-Agent Architecture

### Operators (dynamic, ephemeral)

Delegate tool execution to subagents to preserve the main agent's context for strategy and interpretation. **Use `model: "haiku"` for operators** — they run tools and parse output, they don't need strong reasoning.

**IMPORTANT: Operators must NOT read `abi_reference.md`, `abi_signatures.md` or the `ab-conduct` skill.** The main agent already knows what to do. Give operators the exact command to run — they don't need domain knowledge.

Operators have no predefined roles. The main agent decides at runtime how many to spawn and what each does.

If an operator returns an error, the main agent diagnoses and fixes the problem before respawning.

#### When to delegate vs run inline

Operator spawning costs ~5–15s of overhead and adds one extra hop. Don't delegate trivially; don't skip delegating on anything that could flood the main context.

**Run inline (main agent) when ALL are true:**
- Single tool call
- Expected output < ~500 tokens (one scalar, one small dict, one short list)
- Runtime < ~30s
- CPU-only (no GPU contention with anything else running)

*Examples:* annotating one sequence with ANARCI, computing liabilities on a single variant, reading/parsing a CSV, checking a file's existence, one-shot SCALOP on a single CDR.

**Delegate to an operator when ANY are true:**
- Output is bulky (full tool logs, large dict, many sequences scored)
- Long-running (> ~30s — structure prediction, batch scoring, LICHEN, AntiFold)
- GPU-bound (holds VRAM — check `nvidia-smi` before stacking)
- Batch work that fits naturally in one operator (score N sequences, fold N structures)

*Examples:* AntiFold on a structure, TAP on > ~5 sequences, humanness scoring on a batch, any LICHEN run, any parallel mutate → score → rank chunk.

**When unsure, delegate.** The cost of spawning is small and bounded; the cost of a surprise 10k-token tool dump in main context is large and compounds across the session.

#### Batch at the operator boundary, not the orchestrator boundary

Once you've decided to delegate, the second question is *how many operators*. Operator spawning has fixed overhead (~5–15s + context + JSON round-trip). Pay it once, not 50 times.

An operator is a **context-isolation unit**, not a **tool-invocation unit**. Inside its isolated context it can run the tool as many times as needed — that's cheap. Spawning a new operator is what's expensive.

**Rules:**

1. **Homogeneous cheap work → one operator, loop inside.** Scoring 50 sequences with TAP = one operator that loops over all 50 and returns `primary_result: {per_seq: {id: score, ...}}`. Not 50 operators.
2. **Heterogeneous or independently long work → parallel operators, one unit each.** Folding 3 different antibodies with AntiFold = 3 parallel operators (separate GPU jobs, each a real ~2-min unit of work).
3. **Minimum-work threshold.** An operator should do at least ~30s of real work. If a unit is smaller, either batch it with siblings into one operator or inline it (per the delegate-vs-inline rule above).
4. **GPU contention overrides parallelism.** Even if N units are independently long, check free VRAM with `nvidia-smi` before stacking them. For heavy tools (ablang2, predict_structure), cap concurrency at what current free VRAM actually fits.
5. **One JSON to merge is better than N.** Internal batching gives you a single `primary_result` dict keyed by input ID — trivial to merge into `state.json`. N parallel operators means N JSONs and N error states to reconcile; only worth it when parallelism actually buys wall-time.

**Examples:**

| Task | Right pattern | Wrong pattern |
|---|---|---|
| TAP-score 50 sequences | 1 operator looping internally | 50 operators, one seq each |
| AntiFold 3 distinct antibodies | 3 parallel operators (1 fold each) | 1 operator folding them serially |
| Humanness scoring on 200 variants | 1 operator, internal batching | 10 parallel operators of 20 (only if a single operator can't handle 200 in context) |
| LICHEN run + TAP on the output | 1 operator chaining both | 2 operators passing files |

#### Operator contract (structured I/O)

All operators follow a single contract. The orchestrator constructs the prompt; the operator returns **JSON only** — no prose, no markdown fences, no commentary.

**Required output shape:**

```json
{
  "status": "ok",
  "primary_result": {},
  "artifacts": ["results.csv", "tap_output_20260414_1203/"],
  "summary": "one-line human summary",
  "errors": []
}
```

| Field | Meaning |
|---|---|
| `status` | `"ok"` if the command ran to completion, `"error"` otherwise. |
| `primary_result` | The key fact the orchestrator needs (best score, list of variants, dict of per-sequence scores). Tool-specific — the orchestrator specifies the exact shape in the prompt. |
| `artifacts` | Paths (relative to `$RUN_DIR`) of files/directories produced. Orchestrator uses these to update `state.json["key_files"]`. |
| `summary` | One sentence for the orchestrator's working memory. No verbose logs. |
| `errors` | Empty list on success. On failure: full error text / stack trace. Include any partial artifacts anyway. |

**Why JSON, not markdown:** markdown is for the user. The orchestrator needs deterministic parsing to merge results from N parallel operators and update `state.json`. Markdown-in-means reparsing-out, which drifts.

**Canonical operator prompt template:**

> Do NOT read `abi_reference.md`, `abi_signatures.md` or any skill. Execute the command(s) below and return ONLY the JSON described — no prose, no markdown fences.
>
> **Commands:**
> ```bash
> cd $RUN_DIR
> PYTHONPATH="$AbI_HOME" "$AbI_PYTHON" -c "from claude_agent import execute_<tool>; import json; print(json.dumps(execute_<tool>(...), indent=2))"
> ```
>
> **Return exactly this JSON:**
> ```json
> {
>   "status": "ok",
>   "primary_result": { <EXACT SHAPE THE ORCHESTRATOR SPECIFIES> },
>   "artifacts": [ <relative paths under $RUN_DIR> ],
>   "summary": "<one line>",
>   "errors": []
> }
> ```
>
> On failure: set `status="error"`, put the full error in `errors`, include any partial artifacts. Do NOT retry or debug — the orchestrator handles that.

**Orchestrator responsibilities:**
- Specify the `primary_result` shape concretely in the prompt (e.g., *"`primary_result` is `{\"per_seq\": {seq_id: tap_score, ...}}`"*). Do not leave it underspecified.
- On receiving the JSON: validate `status`, merge `artifacts` into `state.json["key_files"]`, read only `primary_result` + `summary` into working context. Do NOT pull in the raw tool output.
- On `status="error"`: apply the error taxonomy in `failures.md`.

#### Progress streaming (`.status` files)

For any operator expected to run > 60s (structure prediction, batch scoring, LICHEN, AntiFold), include in the operator prompt a requirement to write progress to `$RUN_DIR/operator_<id>.status`.

**Convention:**
- Path: `$RUN_DIR/operator_<id>.status` where `<id>` is a short handle the orchestrator chose (e.g., `tap_batch1`, `antifold_round2`).
- Append one line per update: `<ISO timestamp> | <progress> | <optional ETA>`. Example: `2026-04-14T15:03:21 | 12/50 sequences scored | ETA ~4m`.
- Update frequency: at least every 30s of wall time, or on every major step inside the tool (whichever is sooner).
- Final line on success: `DONE | <artifact paths>`. On failure: `ERROR | <class> | <short summary>`.

**Inject into the operator prompt** alongside the command block:

> Before the main command, run `echo "$(date -Iseconds) | starting | " >> $RUN_DIR/operator_<id>.status`. Inside the Python call, emit progress lines periodically (append to the same file). On exit, append either `DONE | <paths>` or `ERROR | <class> | <summary>`.

**Orchestrator use:**
- Poll `operator_<id>.status` (or `Monitor` it) for long operators instead of blocking on the final JSON.
- A stale `.status` (no update in > 5 min) is the `TIMEOUT` detection signal in `failures.md`.
- The `.status` file is advisory — it never replaces the final JSON return. The JSON is authoritative.

### What stays in the main agent

- Reading `abi_reference.md` / `abi_signatures.md` (needed for strategy)
- Deciding what to do and why
- Interpreting results and choosing next steps
- Communicating with the user
- Final reporting

