# ABagent Multi-Agent Architecture

## Design Rationale

ABagent uses a hierarchical multi-agent architecture where the main agent focuses on strategy and interpretation while dynamically spawning ephemeral operator subagents to execute tool-heavy steps in isolated contexts, preventing context window saturation that degrades reasoning in later workflow stages. After the work is done, a separate critic subagent can review the results if the user wants, persisting across review rounds within the same task to maintain continuity. This separation — strategy in the main agent, execution in operators, verification in the critic — mirrors established patterns from AgentOrchestra, Chain of Agents, and MAR that show hierarchical delegation and separated critique improve both scalability and output quality in multi-agent LLM systems.

### What stays in the main agent vs what gets offloaded

**Main agent retains:** Strategic decisions, the workflow state, which variants exist, what scores they got, and what to do next. This is compact — the full optimization picture fits in a few tables.

**Operators handle:** Raw tool invocations, verbose JSON outputs, error handling/retries, and intermediate parsing. For example, a single TAP run returns nested JSON with dozens of charge metrics — the operator digests that and returns just the 5 flags and the key diagnostic numbers needed for decision-making.

**Concrete example:** Running TAP + liabilities on 8 antibodies requires ~24 tool calls. If done inline, the raw JSON would consume a large portion of the main agent's context. Instead, operators return compact tables, and the main agent retains full strategic awareness throughout the optimization.

**The tradeoff:** The main agent loses the ability to go back and re-examine raw tool output. It trusts the operator's summary. This is usually fine — when a specific number needs double-checking, the main agent can send a follow-up to the operator or spawn a new one. For a multi-step optimization generating 20+ candidates with dozens of tool calls, this pattern is essential — without it, context compression hits earlier and the agent loses track of earlier variants or decisions.

## Architecture

```
┌─────────────────────────────────────────────┐
│              Main Agent                      │
│  (strategist, planner, interpreter)          │
│                                              │
│  - Reads reference files                     │
│  - Decides what to do and why                │
│  - Interprets results                        │
│  - Communicates with user                    │
│  - Spawns operators and critic dynamically   │
├──────────────┬──────────────────────────┤
│              │                              │
▼              ▼                              ▼
┌──────────┐  ┌──────────┐          ┌──────────────┐
│ Operator │  │ Operator │   ...    │    Critic     │
│ (ephemeral)│ │(ephemeral)│         │ (specialized) │
│            │  │           │         │               │
│ Runs tools │  │ Runs tools│         │ Reviews work  │
│ Returns    │  │ Returns   │         │ Identifies    │
│ key results│  │ key results│        │ gaps & fixes  │
└──────────┘  └──────────┘          └──────────────┘
```

### Two Agent Types

**Main Agent** — The strategist. Holds the full workflow knowledge, makes decisions, interprets results, and communicates with the user. Dynamically decides how many operators to spawn and what each should do. Does not run tool-heavy steps directly.

**Operators** — Ephemeral subagents spawned on-the-fly by the main agent. They have no predefined roles or fixed prompts. The main agent tells each operator exactly what to run and what to return. They execute in isolated contexts, so their tool outputs don't consume the main agent's context window. After returning results, they are discarded.

**Critic** — A specialized subagent with its own reference file and evaluation criteria. Runs after the main agent completes its work, if the user wants a review. Reviews the full output for quality, completeness, correct tool usage, and sound reasoning. Returns actionable instructions for improvement. The main agent acts on critic feedback and re-submits to the **same critic** for the next round (up to 3 rounds) — the critic keeps its context across rounds within the same task. For a new task, a fresh critic is spawned.

### Key Design Decisions

1. **Operators are dynamic, not predefined.** The main agent decides at runtime how many operators to use and what each does. Sometimes one operator runs structure prediction + scoring together; sometimes they're separate. This avoids the rigidity of fixed agent roles (supported by DyLAN, Perera et al.).

2. **The critic is the only specialized agent.** It has its own reference file because its evaluation criteria are distinct from execution. Separating critique from action reduces blind spots (supported by MAR, MIRROR).

3. **Context isolation is the primary motivation.** Each operator gets its own context window. Only concise results flow back to the main agent. This preserves the main agent's reasoning quality for strategic decisions (supported by Chain of Agents).

4. **The critic is general-purpose.** It reviews any type of work the agent does — optimization, research planning, tool selection, analysis — not just the optimization workflow.

### Protocols

**Main → Operator protocol:**
- Input: exact command(s) to run, what output to extract, error handling instructions
- Output: concise results (scores as tables, file paths, pass/fail)
- No inter-operator communication

**Main → Critic protocol:**
- Input: path to results and logs in the run directory
- Output: structured review (what's good, problems found with evidence, specific fix instructions)
- Loop: main agent applies fixes, re-submits to critic (up to 3 rounds or score >= 8/10)

**No agent-to-agent communication.** Operators never talk to each other. The critic never talks to operators. All coordination flows through the main agent.

---

## Literature Grounding

This architecture is grounded in recent multi-agent LLM research. Below are the key papers that support each design decision, organized by the aspect they justify.

### Hierarchical Delegation (Main Agent → Operators)

| Paper | Key contribution | How it supports our design |
|-------|-----------------|---------------------------|
| **AgentOrchestra** (Zhang et al., 2025) | TEA protocol; central planner orchestrates specialized sub-agents | Validates hierarchical orchestration with a strategist agent delegating to execution agents |
| **HAWK** (Cheng et al., 2025) | Five-layer architecture separating Workflow (strategy) from Operator (execution) | Direct analogue to our main/operator split |
| **Chain of Agents** (Zhang et al., NeurIPS 2024) | Worker agents handle segments with short context; manager synthesizes | Key finding: *assigning each agent a short context mitigates long-context focus issues* — our core rationale |

- AgentOrchestra: [arXiv:2506.12508](https://arxiv.org/abs/2506.12508)
- HAWK: [arXiv:2507.04067](https://arxiv.org/abs/2507.04067)
- Chain of Agents: [arXiv:2406.02818](https://arxiv.org/abs/2406.02818)

### Dynamic Agent Spawning (No Predefined Roles)

| Paper | Key contribution | How it supports our design |
|-------|-----------------|---------------------------|
| **DyLAN** (Liu et al., COLM 2024) | Dynamic agent selection via Agent Importance Score; deactivates low-performing agents at runtime | Shows dynamic teams outperform fixed ones (up to 25% improvement). Justifies our operators having no predefined roles |
| **Auto-scaling LLM-based MAS** (Perera et al., Frontiers in AI, 2025) | IAAG and DRTAG for automatic agent creation at runtime | Argues *"predefined, fixed, and static agent designs restrict adaptability"* — directly supports our dynamic operator spawning |

- DyLAN: [arXiv:2310.02170](https://arxiv.org/abs/2310.02170)
- Auto-scaling MAS: [Frontiers in AI, 2025](https://doi.org/10.3389/frai.2025.1638227)

### Critic Agent / Self-Reflection

| Paper | Key contribution | How it supports our design |
|-------|-----------------|---------------------------|
| **MAR: Multi-Agent Reflexion** (2025) | Separates acting, diagnosing, critiquing, and aggregating into distinct roles | Key finding: *separating these roles reduces shared blind spots*. Justifies a dedicated critic rather than self-review |
| **MIRROR** (IJCAI 2025) | Dual-reflection: intra-reflection (immediate errors) + inter-reflection (strategic optimization) | Our critic performs inter-reflection — reviewing the full output after completion |
| **COPPER** (NeurIPS 2024) | Dedicated reflector agent that tunes actor behavior via counterfactual PPO | Validates the pattern of a separate review agent improving actor performance |

- MAR: [arXiv:2512.20845](https://arxiv.org/abs/2512.20845)
- MIRROR: [IJCAI 2025 proceedings](https://www.ijcai.org/proceedings/2025/0014.pdf)
- COPPER: [NeurIPS 2024 proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/file/fa54b0edce5eef0bb07654e8ee800cb4-Paper-Conference.pdf)

### Context Window Management as Motivation

| Paper | Key contribution | How it supports our design |
|-------|-----------------|---------------------------|
| **Chain of Agents** (Zhang et al., NeurIPS 2024) | Reduces complexity from n² to nk by giving each agent a short context | Our primary motivation: tool outputs fill context → delegate to isolated subagents |
| **Intrinsic Memory Agents** (2025) | Structured agent-specific memories that preserve specialized perspectives | Supports the idea that different agents benefit from different context contents |
| **OrchVis** (Zhou, 2025) | Human oversight at goal level, not task level | Supports our design where users interact with the main agent's strategic view, not operator details |

- Chain of Agents: [arXiv:2406.02818](https://arxiv.org/abs/2406.02818)
- Intrinsic Memory Agents: [arXiv:2508.08997](https://arxiv.org/abs/2508.08997)
- OrchVis: [arXiv:2510.24937](https://arxiv.org/abs/2510.24937)

---

## Origin

This architecture emerged from practical experience running ABagent for antibody optimization. The optimization workflow requires many sequential tool calls (ANARCI, Humatch, TAP, structure prediction, AntiFold, LICHEN, AbLang2, etc.), each producing substantial output. Running all tools in the main agent's context caused it to lose track of the optimization strategy and make poor decisions in later steps.

The solution — delegating tool execution to subagents — was initially a pragmatic fix for context window pressure. We then recognized this maps to established patterns in the multi-agent LLM literature (hierarchical delegation, dynamic spawning, critic loops) and formalized it as the architecture described above.

The critic agent was added to address a separate problem: the optimizer agent would sometimes skip steps, accept suboptimal results, or fail to try alternative approaches. A dedicated reviewer with its own evaluation criteria catches these issues systematically.
