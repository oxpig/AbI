# operate_13

## Answer
AbLang2 scored the pair in SCORE mode (`chains="HL"`, 229 residues) and returned a pseudo-log-likelihood of **-0.2644** and a confidence of **-0.1092**, both mean-per-token. Per-residue probabilities show the sequence is largely as the model expects, with four clear outliers where the model strongly prefers a different residue: heavy 81 V (p=0.240; model prefers L, 0.756), heavy 85 R (p=0.243; prefers S, 0.711), light 37 L (p=0.162; prefers Q, 0.803) and light 86 S (p=0.181; prefers Y, 0.748) — all framework positions, all classic germline reversions. The lowest-probability heavy positions otherwise sit in CDRH3 (108 E, p=0.117; 100 F, p=0.234), which is expected and is not a liability signal.

## What I ran
- `execute_ablang2_score(heavy=<VH>, light=<VL>, mask_positions_heavy=None, mask_positions_light=None)` — score mode on both chains together; took `pseudo_log_likelihood = -0.2644`, `confidence = -0.1092`, and the `residue_probabilities` lists (121 heavy + 108 light entries).

## Limits
- I passed no masks, so this is scoring only — the tool returned no redesigned sequence. Getting one needs a second call with `mask_positions_*` set (restore mode, argmax).
- The pseudo-log-likelihood is a *language-model* score: it measures how natural the pair looks to a model trained on paired repertoires. It is not an affinity, stability, humanness or developability score, and a single value has no absolute threshold — it is only meaningful compared against variants of the same parent.
- The four flagged positions are model preferences, not validated mutations. Heavy 81/85 and light 37/86 are framework, so reverting them is low-risk structurally, but nothing here tested binding; CDR-proximal changes would need the binding-risk screen first.
- Low probability inside CDRH3 is the normal behaviour of any antibody language model (CDR3 is intrinsically unpredictable) and should not be read as a defect.
- Single run, no seed or temperature involved — the score is deterministic, so no repeat was needed.
