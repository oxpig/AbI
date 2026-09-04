# Anti-IL-3 scFv (AbMPNN parental) — ranking of 9 Selected candidates

**Campaign:** anti-IL-3 (ML case) · **Parental:** `il3_scfv_s723586_abmpnn_1` (AbMPNN computational design)
**Date:** 2026-09-03 · **Run dir:** `outputs/claude_code/il3_scfv_ML_case_rank_2026-09-03_1158`
**Source:** `experimental_seq_final_selection_v260708/ML_case/selected-alternative.csv`, rows where `role` starts with `Selected` (9 primaries) plus the parental as reference.

---

## 0. Scope and the central caveat

The request was to rank these candidates for **expression**, **antigen binding**, and **predicted stability (low size-variant content)**.

**None of the supplied columns measures any of these three properties.** `n_mut_vs_parental`, `n_liabilities`, `risks_itf/cdr/gen`, `TAP_green`, `SPACE2_cluster` and `Vgene_H/L` are constraint-compliance checks and IgG-calibrated developability proxies. Every ranking here is therefore built from the sequences plus tools run in this session, and each judgement is labelled by source.

**Assay context.** Binding was measured by BLI, association-only, at a single 2000 nM concentration of Acro `IL3-H52H9`. Three consequences shaped the analysis:

1. A single-point 2 µM association measurement resolves *"still binds / lost it"*, not a 2-fold on-rate change. The binding column is therefore a **risk-of-losing-binding ordering, not a predicted-affinity ordering**.
2. Association amplitude scales with correctly folded, active material on the sensor, so **expression and stability are confounders of the binding readout**, not independent of it.
3. A domain-swapped scFv dimer is bivalent and shows avidity, so **size-variant content can inflate the response** rather than depress it.

**Two unresolved inputs.** The biosensor capture chemistry is unknown (if it is Protein L, it reads the Vκ FR1 framework, and 8 of 9 candidates carry light-FR1 mutations — loading density may not be comparable across candidates). The scFv linker is not in the supplied data, so domain-swap propensity is assessed from the VH–VL interface rather than from linker length.

---

## 1. Rankings

Full per-candidate table with reasons, evidence source and confidence: **`ranking_table.csv`** / **`ranking_table.md`**.

| Rank | Expression | Binding retention *(least risk first)* | Stability / low size-variant |
|---|---|---|---|
| 1 | **lc4_Ph06_08** | **M1_v0** | **v13_B** |
| 2 | M1_v0 | v13_B | M1_v0 |
| 3 | lc2_16_Mh2_rv | v01_B | lc4_Ph06_08 |
| 4 | v13_B | v09_A | lc2_16_Mh2_rv |
| 5 | v01_B | lc4_Ph06_08 | v01_B |
| 6 | v08_C | v26_C | v26_C |
| 7 | v26_C | v08_C | v08_C |
| 8 | M1x_v3 | M1x_v3 | M1x_v3 |
| 9 | **v09_A** | **lc2_16_Mh2_rv** | **v09_A** |

**Shortest list:** `M1_v0` and `v13_B` are the only two in the top half of all three rankings, and they get there by different routes — M1_v0 by barely changing anything (3 mutations), v13_B by making only mild surface changes. `lc4_Ph06_08` is the best-expressing but pays for it with `V39L` 1.34 Å from a paratope residue.

### How each ranking was built

**Expression** — AbLang2 paired pseudo-log-likelihood and p-IgGen developable-model likelihood (which agree on the ordering: two independent models), ImmuneBuilder fold confidence, TAP PSH, and sequence-derived reading of whether each buried substitution creates a cavity or over-packs.

**Binding retention** — Paragraph places the paratope at 18 residues, **14 heavy / 4 light**, so light-chain framework edits are intrinsically cheap here and heavy-chain ones are not. **No candidate mutates a paratope residue**; all nine are framework-only with CDRs intact. Ranking is by proximity to the paratope, CDR-supporting (Vernier-like) contacts, and VH–VL interface perturbation, which pivots the whole paratope even from a distance.

**Stability / low size-variant** — TAP PSH, fold confidence, VH–VL interface geometry, plus sequence-derived packing consequences. The bottom four each carry a specific defect: `V42A` interface cavity (v08_C), `L4V` cavity plus `A40G` backbone entropy (M1x_v3), `A49V` over-pack plus `G119A` (v26_C), and v09_A's exposed Phe.

---

## 2. Provenance of every judgement

- **Tabulated (supplied CSV):** `n_mut_vs_parental`, `n_liabilities`, `TAP_green` reliability, `SPACE2_cluster`, `fix_applied`, V-gene identity %. Read and reported, but no ranking rests on them.
- **Measured in this run:** TAP (L / PSH / PPC / PNC / SFvCSP), ImmuneBuilder `mean_bfactor`, Paragraph paratope, per-residue rSASA + VH–VL interface distance + CDR/paratope distance (`Bio.PDB.ShrakeRupley` on the predicted PDBs), AbLang2 paired PLL, p-IgGen developable LL, Humatch CNN, `check_liabilities`, ANARCI/IMGT mutation maps.
- **Sequence-derived reasoning:** burial and packing consequences of each substitution, germline J-region identity (checked against `anarci.germlines`), conserved-motif calls.

**Verification note.** Mutation counts computed independently from the sequences match the supplied `n_mut_vs_parental` exactly for all nine. All mutations are framework-only; no CDR is touched in any candidate.

---

## 3. Findings

### 3.1 The candidate that looks worst in the TAP column is arguably the best molecule
`v13_B` is the only candidate that did not clear TAP on this run (SFvCSP −6.0, amber), consistent with the supplied table's `5/6 (mostly)`. It nonetheless ranks **1st for stability and 2nd for binding**. That flag is the one metric whose direction is ambiguous for an scFv (§3.3). It should not be deselected on that basis alone.

### 3.2 `v09_A` is the clearest good-numbers/bad-sequence case
Tabulated: all-green TAP, `6/6 (reliable)`, CNN_L raised 0.544 → 1.0, only 5 mutations. The sequence disagrees. Light FR1 carries `S7F`, which the structure places at **rSASA 0.29 → 0.62 — a newly solvent-exposed aromatic**, a direct aggregation and NSB nucleus. Worst fold confidence in the set (0.356 vs the parental's 0.314). The V-gene call moved IGHV3-30 74% → **IGHV3-53 73%**: away from its germline without arriving at another. Ranked 9th for expression and stability; 4th for binding only because its mutations fall far from the paratope. In BLI this combination is a trap — it will likely give a weak trace for reasons unrelated to its paratope.

### 3.3 All nine moved SFvCSP toward zero, and for an scFv the sign of that is unresolved
The parental is VH −2.36 / VL +2.48 at pH 7.4, SFvCSP −12.0. Every candidate reduced that asymmetry by +6 to +12. Two opposing readings:

- **(a) TAP's rationale** — a charge-asymmetric Fv drives intermolecular head-to-tail self-association, so clearing it helps.
- **(b) scFv-specific** — VH–VL pairing is intramolecular and linker-mediated, and those opposite charges steer the correctly-paired monomer over the domain-swapped dimer. Removing them favours swap.

TAP is calibrated on **IgGs, where CH1/CL dominate pairing** and (b) does not apply. The campaign may have optimised away a force it needed.

**Distinguishing experiment:** SEC-MALS across concentration *and* ionic strength. Charge-driven self-association is salt-sensitive; domain swap is not.

### 3.4 The 13 liabilities were never fixable, and the reason matters more than the number
Identical in all ten — nothing gained or lost, verified per-motif. Itemised:

| Liability | IMGT | Region | In paratope? |
|---|---|---|---|
| `NNT` N-glycosylation sequon | 59–63 | CDR-H2 | **N59 and N62 both yes** |
| `NT` deamidation | 62–63 | CDR-H2 | **yes** |
| Met oxidation | 37 | CDR-H1 | **yes** |
| Met oxidation | 57 | CDR-H2 | **yes** |
| `DG` isomerisation | 113–114 | CDR-H3 | no |
| `DD` isomerisation | 116–117 | CDR-H3 | no |
| Trp oxidation | L38 | CDR-L1 | **yes** |
| Trp oxidation | 41, 52, 118 | FR2, FR4 | no — conserved buried Trp, not realistically fixable |
| N-terminal pyroglutamate | E1 | FR1 | no — CMC-managed |
| Met oxidation | L4 | light FR1 | no |

The count is dominated by conserved tryptophans plus **CDR-resident motifs the campaign was forbidden to touch**. The molecule's real liabilities are Met oxidation and Asn deamidation *directly on the binding surface*, plus CDR-H3 isomerisation. In mammalian expression, partial occupancy at the CDR-H2 sequon yields glycoform heterogeneity that is simultaneously a charge variant, a size variant and a binding-blocker.

**This is a molecule problem inherited from the AbMPNN design, not a campaign failure** — but it is unaddressed, and no framework fix can address it.

### 3.5 `v26_C` carries a mutation no tabulated column can see
`G119A` changes light FR4 to `F-A-QGTK`. Checked against ANARCI's germline table: human IGKJ carries **G at that position in J1/J2/J4/J5 and P in J3 — A in none**. A non-germline substitution in the conserved FGxGT J motif, buried, at the VH–VL interface. With the worst p-IgGen score in the set, v26_C is a drop candidate.

### 3.6 The shared `V124L` is legitimate — correcting the obvious suspicion
It appears in all nine, which normally reads as an unsearched universal edit. It is not arbitrary: the parental light FR4 is a J1/J2 hybrid (`YT-FGQGTK-V-EIK`), and `V124L` makes it an **exact `IGKJ2*01` match**. Verified against the germline table.

### 3.7 The charge fixes are de-humanising, which the humanness columns hide
`R18Q` (6/9) and `K45Q` (4/9) move the light chain **away** from IGKV1 germline. Light-chain germline identity falls from the parental's 85% to 78–84% in **every** candidate. Humatch CNN_L rises anyway (0.544 → ~1.0) because the CNN scores human-likeness, not germline identity. Both readings are correct; they measure different things, and the immunogenicity argument rests on the one that got worse.

### 3.8 Free-cysteine audit
Clean. Exactly 2 Cys per chain (IMGT 23, 104) in all ten. No new N-glycosylation sequons introduced in any candidate; no new `DP`/`DG`/`NG` clip motifs.

---

## 4. Implications for the BLI experiment

- **False-negative binding risk:** `v09_A`, `M1x_v3` and `v08_C` rank 9th/8th/6th–7th for expression and stability while sitting mid-table for actual paratope risk. A weak trace from any of these should **not** be read as lost binding without an SEC check on the loaded material first.
- **Avidity inflation risk:** the same three are the likeliest to carry domain-swapped dimer, which is bivalent and would *raise* the response. The best-looking trace may be the dimer-richest sample.
- **Non-specific binding:** 2 µM analyte is high enough that NSB is live. `v01_B` (PSH 392.7) and `M1_v0` (389.8) carry the most hydrophobic surfaces in the set, both above the parental.
- **Loading comparability:** if capture is Protein L, it reads Vκ FR1 — and 8 of 9 candidates mutate light FR1 (`v09_A` most heavily, `T5A` + `S7F`). Response amplitudes would need normalising to loading before candidates are compared.

---

## 5. Artifacts

| File | Contents |
|---|---|
| `ranking_table.csv` / `.md` | Per-candidate ranks, reason, evidence source, confidence |
| `results_ML_case.csv` | Full metric table, standard campaign header |
| `mut_structural_context.json` | Per-mutation rSASA, VH–VL interface distance, CDR/paratope distance, paratope probability |
| `tap_summary.json`, `tap_raw.json` | TAP metrics and flags, all 10 |
| `struct_paratope.json` | Paragraph paratope calls, all 10 |
| `lm_scores.json` | AbLang2, p-IgGen, Humatch scores |
| `liabilities_scalop.json` | Per-chain liability inventory + CDR canonical forms |
| `candidates.json` | IMGT-mapped mutation lists vs parental |
| `structures_batch_20260903_123842_3d60e0/` | 10 predicted PDBs |

**Tool parameters used:** `run_tap` batch, `ncores=4` · `predict_structure` batch (10) · `run_paragraph` `heavy_chain="H"`, `light_chain="L"`, threshold 0.734 · `ablang2_score` no masks → score mode · `run_piggen` score mode, `developable=True` · `humatch_classify` batch. No sequence was generated or modified in this session.
