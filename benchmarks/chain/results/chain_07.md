## Answer

Most- to least-likely to be seen in a natural repertoire: **K13R > E11D > K14R ≈ V12I**. The gaps are small and the bottom two are not robustly ordered — paired pseudo-log-likelihood puts K14R just above V12I, a single-position mask reverses them. The larger result is that all four fall well below the parental (PLL −0.124 vs −0.237 to −0.261): the parental is germline IGHV5-51\*01 at all four positions and AbLang2 independently reconstructs EVKK there at 0.978–0.982, so every one of these substitutions moves the sequence away from what the model expects, none toward it.

## What I ran

- `execute_anarci_number` on the heavy chain — human heavy, IGHV5-51\*01 / IGHJ6\*03 both at score 1.0, quality GOOD. A direct `run_anarci` (`scheme="imgt"`, same library) gave the position map: an IMGT gap at 10, so IMGT 11/12/13/14 = sequence positions 10/11/12/13 = E/V/K/K — the labels are IMGT-numbered, not raw-sequence.
- `execute_mutate_sequence` ×4, IMGT format (`"E11D"`, `"V12I"`, `"K13R"`, `"K14R"`) — four heavies, each exactly one difference, at sequence positions 10/11/12/13 as predicted.
- `execute_ablang2_score` ×5, paired `heavy`+`light`, no masks — mean-per-token `pseudo_log_likelihood`: parental −0.1237, K13R −0.23669, E11D −0.23672, K14R −0.25595, V12I −0.26081. This is the ranking; K13R and E11D are tied here, 3×10⁻⁵ apart.
- Same calls' `residue_probabilities`, mutant residue scored in its own context — K13R 0.0353, E11D 0.0165, K14R 0.0052, V12I 0.0032. This, not the PLL, is what separates K13R from E11D.
- `execute_ablang2_score` ×4 with `mask_positions_heavy=[10]`, `[11]`, `[12]`, `[13]` separately — probability of the mutant residue in parental context: R 0.0095 (rank 2), D 0.0050 (3), I 0.0032 (3), R 0.0025 (5). Every mask restores the parental residue.

## Limits

- **No empirical repertoire count was measured.** This is an AbLang2 model likelihood, not an OAS frequency. KA-Search was deliberately skipped: one FR1 residue moves whole-sequence identity by under 1%, too little to separate four single mutants.
- **The bottom two are a tie, not an order.** K14R vs V12I flips between the PLL and the single-mask readout, both margins ≤0.005. Treat them as jointly last.
- K13R over E11D rests on the position-probability readouts alone; the PLL does not separate them.
- All four sit at ~0.003–0.035 against a parental residue at ~0.98 — "most likely" here still means strongly disfavoured.
- Nothing here measures binding, stability, expression or developability. Low repertoire likelihood is not a prediction of non-function.
