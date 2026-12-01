# AbAI — research material

This branch holds the benchmark suite, datasets and supplementary results behind
AbAI. It is kept here, rather than on `main`, for one reason: installing the
plugin downloads the whole default branch, and none of this material is needed
to run AbAI. Keeping it off `main` cut the download from 8.2 MB to 1.4 MB.

Nothing here is imported by any shipped code. It is published so the results can
be checked, not so they can be installed.

| Path | What it is |
|---|---|
| `benchmarks/` | The benchmark cases, prompts and PDB assets used to evaluate the agent |
| `data/` | Hu-mAb benchmark inputs and TheraSAbDab ground truth, the experimental selection set, and agent-produced rankings |
| `supp/` | Supplementary Hu-mAb results |
| `AbAI_campaign_records.zip` | Records from the optimization campaigns |

The code, skills and environment live on [`main`](https://github.com/oxpig/AbAI/tree/main).

To get this material:

```bash
git clone --branch research https://github.com/oxpig/AbAI.git AbAI-research
```
