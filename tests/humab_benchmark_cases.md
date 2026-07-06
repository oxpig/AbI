# HumAb Benchmark

Optimize all antibodies listed in `data/benchmark_input.csv` for therapeutic use.

The CSV has columns: `case_id`, `heavy`, `light`. Each row is one antibody to optimize.

For each antibody, provide 5 best candidates.

## How to Save Results

Save one CSV per case in your output directory:

```
results_case_<case_id>.csv
```

Each CSV must have these columns:

| Column | Description |
|--------|-------------|
| case_id | The case number from benchmark_input.csv |
| name | Candidate name (e.g., "Humanized_v1", "AntiFold_CDR_v3") |
| VH | Full heavy chain sequence |
| VL | Full light chain sequence |
| CNN_H | Humanness score (heavy) |
| CNN_L | Humanness score (light) |
| CNN_P | Humanness score (paired) |
| TAP_flags | TAP flag summary (e.g., "all_green" or "PSH:amber,SFvCSP:red") |
| liabilities_H | Number of liabilities (heavy) |
| liabilities_L | Number of liabilities (light) |
| binding_risk | Estimated binding risk if CDRs were modified |

Include the original (starting) sequence as the first row of each CSV.
