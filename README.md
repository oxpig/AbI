# AbI — research material

This branch holds everything behind the paper: the benchmark suite, the
baseline comparison against Claude on its own, the datasets, and the records
from the optimization campaigns.

It is kept here rather than on `main` for one reason. Installing the plugin
downloads the whole default branch, and none of this is needed to run AbI;
keeping it off `main` cut the install from 8.2 MB to 1.4 MB. Nothing here is
imported by any shipped code. It is published so the results can be checked,
not so they can be installed.

```bash
git clone --branch research https://github.com/oxpig/AbI.git AbI-research
```

The code, the skills and the environment live on
[`main`](https://github.com/oxpig/AbI/tree/main).

## What is here

| Path | What it is |
|---|---|
| `benchmarks/` | The benchmark cases, prompts and assets the agent is evaluated on, one directory per task family |
| `benchmarks/claude_comparison/` | The same work asked of Claude with no AbI installed, and what it answered |
| `data/` | Hu-mAb benchmark inputs, TheraSAbDab ground truth, the experimental selection set, and the agent's rankings |
| `AbAI_campaign_records.zip` | Records from the optimization campaigns, under the project's former name |

### `benchmarks/`

One directory per task family — `validate`, `apply`, `chain`, `explain`,
`operate`, `optimize`, `recommend`, `search` — each holding the prompts, the
input structures or sequences, and the recorded output. These are the cases
the agent is scored on.

The handful of prompts that double as a quick skill check live on `main`, in
`tests/`. What is here is the full set, with its assets and its results.

### `benchmarks/claude_comparison/`

The baseline: the same work put to Claude with no AbI installed, so that the
difference is attributable to the tools and the operating rules rather than to
the model.

- `validate/` — five validation cases. `prompts_raw/` is what was asked, and
  `results/` holds each answer twice, as Markdown for a reader and as JSON for
  scoring.
- `experimental_case_study/` — the optimization prompt used for the
  experimental evaluation, with run logs for Anti-IL-3, Lorvotuzumab and
  Omalizumab, each alongside its reference-seed counterpart.

Read these as the baseline, not as AbI's results. In `validate_01` the model
records that no numbering tool was installed and that it therefore did the
analysis itself — which is exactly the behaviour AbI's `ab-conduct` rules
exist to replace with a measurement.

### `data/`

- `HumAb_benchmark_input.csv`, `HumAb_therasabdab_ground_truth.csv` — the
  humanisation benchmark and what it is scored against.
- `benchmark_input.csv` — the general benchmark input set.
- `experimental_seq_final_selection_v260708.zip` — the sequences taken forward
  to experiment.
- `ranking_by_agent/` — the agent's own rankings, as produced.
- `prompts_for_experimental_evaluation.txt` — the prompt behind the
  experimental selection.

## Adding to this branch

Benchmark output, datasets and campaign records belong here. Anything added to
`main` ships to every install, so that is the wrong place for them. When you
add a directory, give it a row in the table above.
