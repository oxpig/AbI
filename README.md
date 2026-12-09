# AbI — research material

Benchmarking and research materials for AbI. The code, the skills and the
environment are on [`main`](https://github.com/oxpig/AbI/tree/main).

```bash
git clone --branch research https://github.com/oxpig/AbI.git AbI-research
```

| Path | What it is |
|---|---|
| `benchmarks/` | Benchmark cases, prompts and assets, one directory per task family: `validate`, `apply`, `chain`, `explain`, `operate`, `optimize`, `recommend`, `search` |
| `benchmarks/claude_comparison/` | The same work put to Claude with no AbI installed — a baseline, not AbI's results. Five validation cases, and the experimental case study for Anti-IL-3, Lorvotuzumab and Omalizumab |
| `data/` | Hu-mAb benchmark input and TheraSAbDab ground truth; `media-2.xlsx`, the measured MPNN-designed nanobodies and scFvs behind the AI-generated case (PD-L1, IL-3, IL-20, BHRF1, with Kd); the experimental selection set and its prompt; and the agent's rankings |
| `AbAI_campaign_records.zip` | Records from the optimization campaigns, under the project's former name |

New benchmark output goes here, not on `main` — anything on `main` ships with
every install.
