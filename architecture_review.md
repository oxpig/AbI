# ABagent Architecture Review

Review of the ABagent multi-agent system for OPIG antibody engineering tools. Orchestrator–subagent pattern: a main Opus agent decomposes tasks and delegates tool execution to ephemeral Haiku operators, with an optional specialized critic.

## What Works Well

**Context isolation via ephemeral operators.** Delegating tool execution to Haiku subagents protects the orchestrator's context from verbose tool logs, stack traces, and structural data dumps. This is the single highest-leverage choice in the design — Opus context is the scarce resource, and you're spending it on reasoning rather than parsing.

**State externalization (`state.json`).** Survives compression and crashes. Critical for long optimization loops where a single CUDA OOM mid-run could otherwise lose hours of work.

**Reference-file separation.** `abagent_reference.md` (domain) vs `CLAUDE.md` (behavior) vs `critic_reference.md` (review rubric) keeps each prompt focused. Operators explicitly *not* reading references avoids context pollution and prompt drift.

**Critic loop with bounded rounds.** The "score ≥8 OR 3 rounds OR no improvements" stopping rule prevents infinite refinement — a common failure mode in self-critique systems.

## Concrete Improvements

### 1. Typed operator contracts
Right now operators receive freeform prompts. Define a small set of operator templates (`run_tool`, `score_batch`, `parallel_mutate`) with structured inputs/outputs (JSON in, JSON out). Reduces ambiguity, makes failures parseable, and lets the orchestrator validate before acting on results.

### 2. Result schema enforcement
Have operators return JSON with a fixed shape (`{status, primary_metric, artifacts: [paths], errors: []}`) rather than markdown tables. The orchestrator can then merge results from N parallel operators deterministically. Markdown is for the user; JSON is for the orchestrator.

### 3. Resource broker, not free-for-all
Replace "be aware of VRAM" with a tiny `gpu_lease.json` lock file that operators acquire/release. Prevents two parallel operators from each thinking 24 GB is free. Even a flock-based 10-line wrapper is enough.

### 4. Idempotent tool wrappers
Each tool call should hash its inputs and skip re-execution if the output exists. Combined with the round-N file naming convention, this makes critic loops much cheaper.

### 5. Explicit "delegate vs inline" rule
Add a heuristic to CLAUDE.md: *"Inline if output is <500 tokens AND single tool call. Delegate otherwise."* Currently the choice is left to judgment, which drifts.

### 6. Critic with read-only tool access
Let the critic actually re-run a scoring tool to verify a claim, rather than only reading logs. Prevents the orchestrator from fabricating numbers the critic can't catch.

### 7. Structured error taxonomy
Replace "diagnose the error" with a small enum (`OOM`, `TIMEOUT`, `MISSING_INPUT`, `TOOL_BUG`, `BAD_SEQUENCE`) and a dispatch table. Each class has a fixed first-response action — faster and more reliable than reasoning from scratch each time.

## Key Limitations & Workarounds

| Limitation | Why it bites here | Workaround |
|---|---|---|
| **Subagent statelessness** | Operators can't learn across calls; the same tool failure recurs across rounds. | Maintain a `lessons.json` (e.g., "AntiFold needs `--temperature 0.1` for nanobodies") that the orchestrator injects into operator prompts. Promote stable lessons to `abagent_reference.md`. |
| **No streaming from operators** | A 10-min AntiFold run gives the orchestrator nothing until completion; can't detect early failure. | Have operators write incremental status to `$RUN_DIR/operator_<id>.status` and use `Monitor` on long-running tasks. |
| **Context window vs. multi-round optimization** | Iterative campaigns (mutate → score → select × 20) blow context even with delegation. | Aggressive summarization of completed rounds — keep only the Pareto front + best-of-round in working context. Archive full logs to disk; reload only on demand. |
| **Tool call latency dominates** | Each operator spawn is ~5–15s overhead. 50 sequential single-mutation scorings is wasteful. | Batch at the operator boundary, not the orchestrator boundary. One operator scoring 50 sequences > 50 operators scoring 1. |
| **Critic can collude with orchestrator's framing** | Both share the task description; critic inherits orchestrator's blind spots. | Give the critic only `$RUN_DIR` contents + `abagent_reference.md`, *not* the orchestrator's chain of reasoning. Forces independent re-derivation. |
| **No cross-session learning of campaign-level patterns** | Each new optimization starts from scratch even if you've run 30 similar ones. | A `campaign_history/` directory with one-paragraph postmortems per run, indexed by target type (HER2, IL-6, etc.). Orchestrator greps it at session start. |
| **Hard to verify scientific correctness** | Agents will happily report a TAP score without flagging that the input had a missing CDR. | Add a mandatory pre-flight validator subagent for any sequence-input tool: structure parses, CDRs annotated, no ambiguous residues. Cheap insurance. |
| **`SendMessage` to a critic across long gaps** | If the critic agent times out or context-compresses between rounds, "same critic" guarantee breaks. | Persist critic state in `$RUN_DIR/critic_state.json` so a fresh critic spawn can reconstruct prior rounds' reasoning, not just prior reviews. |

## Larger Suggestion: Campaign Manager tier

Consider promoting the **optimization workflow itself** to a first-class subagent type (a "Campaign Manager") rather than living in the orchestrator. The orchestrator handles user dialogue and task routing; the Campaign Manager owns the mutate→score→select loop, `state.json`, and the critic loop for that campaign. This gives a clean three-tier system (Orchestrator → Manager → Operators) and makes it trivial to run multiple campaigns in parallel — which matters as soon as a user asks "optimize these 3 antibodies against their respective targets."
