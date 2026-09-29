# optimize_01

## Answer

Framework-only humanization cleared both humanness tools: Humatch CNN_H rose 0.0 → 1.0 and CNN_L 0.0 → 0.997, while Hu-mAb went from "not human" on both chains (heavy 0.0 vs threshold 0.52, light 0.0 vs 0.475) to human on both (heavy 0.720 vs 0.575, light 0.755 vs 0.720). All six CDRs are byte-identical to the input — 33 mutations, every one framework — TAP stays green on all five metrics, and liability counts return to the input's H 6 / L 4. ANARCI's closest germline flipped from mouse `IGHV5-12-2*01` / `IGKV1-110*01` to human `IGHV3-23*03` / `IGKV1-39*01`.

Heavy: `EVKLVESGGGLVQPGGSLRLSCAVSGFTFSRYSMSWVRQTPGKGLELVAQINSVGNSTYYADSVKGRFTISRDNSKYTLYLQMSGLRVDDTATYYCASGDYWGQGTTVTVSS`
Light: `DIQMTQSPSSLSASLGDRVTITCRASQSLIYSDGNAYLHWFQQKPGKAPKLLIYKVSNLFSGVPSRFSGSGSGTDFTLTISRLQTEDLATYYCSQSTHVPWTFGQGTKLEIK`

## What I ran

- `execute_anarci_number` — both chains, IMGT; H + K, quality GOOD, mouse germlines on input → human `IGHV3-23*03` / `IGKV1-39*01` on output.
- `execute_humatch_classify` — parental; the before: CNN_H 0.0, CNN_L 0.0.
- `execute_run_humab` — `score_only=True`, parental; not-human both chains (0.0 vs 0.52 / 0.475).
- `execute_humatch_humanise` — `target_gene_H/L` = auto, (hv3,kv1), (hv1,kv3); hv3_kv1 best, CNN_P 1.0 at 32 mutations.
- `execute_run_humab` — `score_only=False`, `vgene_h=hv3`, `vgene_l=kv1`, on the Humatch output; +1 framework mutation per chain lifted heavy 0.44 → 0.715.
- `execute_check_liabilities` — each variant; isolated the one liability humanization added, Trp-ox `W@[52]`.
- `execute_suggest_liability_fixes` — heavy; proposed W52Y / W52F.
- `execute_ablang2_score` — mask at IMGT 52 paired with the real VL; W 0.759, and C 0.0795 which I rejected as a third cysteine.
- `execute_mutate_sequence` — W52Y/F/R/L/S; all five cleared both tools, so W52L (revert to parental) was chosen.
- `execute_run_tap` — batch, `ncores=4`; five green flags, SFvCSP 1.2 → 8.4.
- `execute_predict_structure` — final; mean_bfactor 0.388, and its PDB put H52 3.2 Å from CDR-L3.

## Limits

- No antigen, so binding is inferred from CDR identity plus a structural contact screen, never measured. A binding assay is still owed.
- Three input liabilities survive because they sit inside CDRs: the `NST` glycosylation sequon and both `NS` deamidation motifs in CDR-H2, and `DG` isomerization in CDR-L1.
- Humatch gave CNN_P 0.982 on the input while both per-chain scores were 0.0, so CNN_P alone is unreliable here; the verdict rests on per-chain scores plus Hu-mAb.
- Structural roles come from a predicted structure (0.388 Å mean RMSPE vs the input's 0.342), not a crystal.
- One candidate was requested, so no diversification ran; four equally-valid W52 alternatives sit in `results_optimize_01.csv`.
