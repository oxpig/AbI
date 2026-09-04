# Omalizumab campaign — ranking of the 18 primaries for expression, binding and size-variant stability

**Summary table:** [`ranking_summary.csv`](ranking_summary.csv) / [`ranking_summary.md`](ranking_summary.md)
— one row per candidate (18 primaries + the 2 references), with the three ranks, a written
reason for every row, the evidence source, and a confidence level.

**Supporting files:** `evidence_table.csv` (all raw metrics), `rankings_full.csv` (rank
components), `ranking_expression.csv` / `ranking_binding.csv` / `ranking_stability.csv`,
`mutation_structural_profile.csv` (all 723 mutations with burial, CDR contacts, ΔVolume,
paratope probability), `pdbs/` (20 ABodyBuilder2 models), `annot.json`, `dev.json`,
`lm.json`, `struct_an.json`, `state.json`, `scripts/`.

Run dir: `outputs/claude_code/omalizumab_rank_2026-09-03_1113`
Host had **no GPU**; all GPU tools ran on CPU. Read-only: no sequence was modified.

## Scope and the central caveat

None of the 13 tabulated columns measures expression, antigen binding, or size-variant
content. `Vgene_*`, `n_mutations_*`, `n_liabilities`, `risks(itf/cdr/gen)+TAP`,
`SPACE2_cluster` and `fix_applied` are provenance and process bookkeeping. Neither does
anything I ran: these are all **proxies**, and the rankings are ordinal judgements built
from them plus direct reading of the sequences and predicted structures.

Independently reproduced from the sequences (not taken from the table):
* `run_tap` batch — **all 18 primaries are TAP all-green**; parental is SFvCSP-amber. Claim holds.
* `humatch_classify` batch — **all 18 have CNN_P > 0.8** (lowest C17 at 0.935). Claim holds.
* ANARCI — **IMGT CDRs are byte-identical across all 20**. "CDRs preserved" holds *under IMGT*.
* All chains carry exactly 2 Cys — **no free cysteine anywhere** (D01's C128S fix confirmed).

So the campaign met its stated gates. Everything below concerns what those gates did not look at.

## The structural fact the rankings turn on

Two positions immediately C-terminal to IMGT CDR-H1 are **fully buried CDR scaffolding**,
measured on the parental ABodyBuilder2 model (Shrake-Rupley SASA + 4.5 Å side-chain contacts):

| position | residue | rel. SASA | side-chain contacts to CDR residues | Paragraph paratope prob. |
|---|---|---|---|---|
| H39 | Trp | **0.0 %** | **14** — CDR-H1 (28,29,30,31,35-38), CDR-H2 (56,57,58), CDR-H3 (105,106,107) | 0.019 |
| H40 | Asn | **0.0 %** | **7** — CDR-H1 (38), CDR-H2 (56), CDR-H3 (105,106,107,113,115) | 0.021 |

They are not paratope residues — Paragraph correctly scores them ~0.02 because they are
buried. They are the scaffold *underneath* all three heavy CDRs. IMGT calls them FR2;
Kabat CDR-H1 is `GYSWN` and North CDR-H1 is `AVSGYSITSGYSWN` — both **include** them
(from TAP's own multi-scheme output).

Changes made there:

| candidate | change | ΔVolume | consequence |
|---|---|---|---|
| D28, D02, D01 | **H39 W→M** | **−64.9 Å³** | cavity directly beneath CDR-H1/H2/H3; adds an oxidisable Met in the VH core |
| D40 | **H40 N→W** | **+113.7 Å³** | over-packing under CDR-H3; also creates a `W39-W40-W41` triple-Trp run |
| D34, D20, D25, D40 | **H87 F→A** | **−101.3 Å³** | buried Phe (0 % SASA, 3 CDR contacts) deleted; germline-driven, classic back-mutation candidate |

The campaign log (line 327) considered and dismissed this: *"The earlier 'W36/W35' flags
were FALSE — those are Kabat; IMGT fold Trp = W41. Parental is G at IMGT36/35."* The
invariant fold Trp (IMGT 41) is indeed intact in every candidate. But the flag concerned
**Kabat** H35/H36, which map to **IMGT 39/40**, not IMGT 35/36. The dismissal answered the
wrong coordinate, and the v6 fold-criticality exclusion set `{23, 41, 104, 118}` does not
cover 39/40.

Nothing else in the pipeline would catch it either: SCALOP returns the identical canonical
form (`H1-14-A`) for all 20, because canonical class depends on backbone conformation, not
this side chain.

## Ranking 1 — Expression

Proxies: p-IgGen pair likelihood (developable + standard model), AbLang2 paired PLL,
ABodyBuilder2 confidence, count of buried-core mutations, LICHEN light perplexity.
Rationale: sequences that a paired antibody LM finds unlikely, and that fold less
canonically, tend to express worse. **No component measures titre.**

| # | candidate | set | note |
|---|---|---|---|
| 1 | v14 | alternative | best p-IgGen of the set |
| 2 | v06 | alternative | only 3 mutations, 1 buried |
| 3 | v03 | alternative | 0 buried-core mutations |
| 4 | v35 | alternative | |
| 5 | v09 | alternative | 0 buried-core mutations |
| 6 | L_HC_0 | alternative | 5 buried; heaviest of the alternatives |
| 7 | C15 | close | best non-alternative |
| 8 | C17 | close | |
| 9 | C18 | close | |
| 10 | D01 | diverse | best diverse |
| 11 | D37 | diverse | worst ABB confidence tier but good p-IgGen |
| 12 | D34 | diverse | worst AbLang2 PLL of all (−1.128) |
| 13 | D02 | diverse | |
| 14 | D28 | diverse | worst LICHEN perplexity (3.65) |
| 15 | C16 | close | worst p-IgGen of all (−2.31); an outlier within `close` |
| 16 | D40 | diverse | |
| 17 | D20 | diverse | worst ABB confidence (0.326) |
| 18 | D25 | diverse | 70 mutations, 24 buried — most divergent |

## Ranking 2 — Antigen binding

Proxies: buried CDR-scaffold mutations with large volume change (weighted hardest),
mutations on Paragraph-predicted paratope residues, IMGT-CDR edits, VH/VL interface
mutations, CDR-H3 flexibility shift, total mutation load.

| # | candidate | set | note |
|---|---|---|---|
| 1 | v03 | alternative | 3 framework mutations, none buried, none near paratope |
| 2 | v06 | alternative | |
| 3= | v14 | alternative | |
| 3= | v09 | alternative | |
| 5 | v35 | alternative | |
| 6 | C17 | close | |
| 7 | C15 | close | |
| 8 | C18 | close | |
| 9 | D37 | diverse | best diverse, but L66 Y→S at a 0.57-probability contact |
| 10 | **L_HC_0** | alternative | **L66 Y→R on a 0.818-probability paratope residue** — see issues |
| 11 | C16 | close | |
| 12 | D34 | diverse | H87 F→A |
| 13 | D20 | diverse | H87 F→A |
| 14 | D01 | diverse | H39 W→M |
| 15 | D25 | diverse | H87 F→A, 70 mutations |
| 16 | D28 | diverse | H39 W→M |
| 17 | D40 | diverse | H40 N→W **and** H87 F→A |
| 18 | D02 | diverse | H39 W→M + L55 Y→F on a 0.737 contact |

## Ranking 3 — Predicted stability / low size-variant content

Covers both HMW (aggregate) and LMW (clip) routes. Proxies: TAP PSH / PNC / PPC patches,
total buried cavity volume created, Met count, Trp count, ABB confidence, Fv net-charge
shift vs parental, plus hard penalties for a **new framework fragmentation site**, a **new
NG deamidation site**, and a **net Trp gain**.

| # | candidate | set | note |
|---|---|---|---|
| 1 | v06 | alternative | essentially parental-equivalent |
| 2 | v03 | alternative | |
| 3 | v14 | alternative | |
| 4 | v09 | alternative | |
| 5 | v35 | alternative | |
| 6 | L_HC_0 | alternative | highest PSH of the set (375.6 vs parental 363.4) |
| 7 | C15 | close | best non-alternative; 0 Met in VH |
| 8 | C17 | close | penalised for new NG |
| 9 | D01 | diverse | best diverse |
| 10 | C18 | close | |
| 11 | D02 | diverse | |
| 12 | D34 | diverse | |
| 13 | D37 | diverse | highest PSH of all (377.0) + new NG |
| 14 | D28 | diverse | 3 Met in VH; PNC 4.86 |
| 15 | **C16** | close | **new framework Asp-Pro at IMGT 8-9** — see issues |
| 16 | D20 | diverse | PNC 6.00 (2× parental) |
| 17 | D40 | diverse | triple-Trp run; 6 Trp in VH |
| 18 | D25 | diverse | PNC 6.09, largest cavity volume (−494 Å³) |

## Issues

### 1. `n_liabilities` is framework-blind — and two candidates exploit exactly that gap
`check_liabilities` scopes its deamidation (`N[GST]`) and fragmentation (`DP`) rules to
`cdrs_verniers`. Framework motifs are therefore never counted:
* **C16** has a heavy-chain **`SDPG` at IMGT 8-9** — an acid-labile Asp-Pro bond, the
  classic LMW-clip liability. It is not in the tool's output and not in `n_liabilities`,
  which for C16 reads **10 — the *lowest* in the `close` set**.
* **C17 and D37** each gain a framework **`PGNG` at IMGT 48-49** — Asn-Gly, the fastest
  deamidation motif there is. Both still read `n_liabilities` = 11, same as the parental.

### 2. L_HC_0 — the best-looking numbers, the worst paratope change
Its row reads 11 mutations from therapeutic, `0 / 0 / 4` risk, TAP all-green, CNN_P 0.991,
and it is in the *most conservative* campaign. But it carries **L66 Y→R** on a residue its
own structure predicts as a paratope contact at **p = 0.818**, 30 % solvent-exposed. Tyr is
the most paratope-enriched residue in antibodies; swapping it for Arg on an exposed contact
is the single highest direct binding risk in the whole set. It also carries L55 Y→S
(Vernier) and L99 F→S, and has the highest hydrophobic patch of the 18 (PSH 375.6). This is
the clearest case of good numbers over a bad sequence.

### 3. The SFvCSP fix was bought with a large negative-charge shift
The flag was cleared by acidifying VH so that both chains are negative and the product
turns positive. Fv net charge falls from **−3 (parental)** to **−8/−9** in the `close` set
and −5 to −8 in `diverse`. D20 and D25 finish with **PNC 6.00 / 6.09, roughly double the
parental's 3.13**, plus the largest PPC values. All still green, but that is a real
self-association and viscosity direction, and it pushes Fv pI down toward formulation pH.

Related: several "all-green" SFvCSP values are still **negative** — D28 −1.74, C17 −0.78,
L_HC_0 −0.57, v14/v06 −1.98. They pass because TAP's amber threshold sits well below zero,
not because the charge asymmetry was reversed. That is a threshold pass, not a margin.

### 4. Humanisation did not fully land on human germline
For 7 of the 18 primaries the closest germline in ANARCI's whole database is **murine**,
not human — D37 heavy is +5.1 points closer to mouse IGHV3-6 than to any human gene, C17
+3.1, C18 +1.0, and the D20/D28/D02/D40 lights are closer to mouse IGKV3-4 than to human
IGKV3-11 (D28 by +4.0). The table's `Vgene_H`/`Vgene_L` column reports the *intended*
human gene, so the discrepancy is invisible there. Humatch still scores all of them
CNN_P > 0.8, and ANARCI is explicitly not a primary species-annotation tool, so treat this
as an indication needing a dedicated immunogenicity read — but the direction is wrong for a
humanisation campaign.

### 5. Oxidation load rose in the diverse set
VH Met count: parental 1, D34/D20/D25/D40/D01 = 2, **D28/D02 = 3**. In D28/D02/D01 one of
those is the new buried M39. D40 goes the other way and reaches **6 Trp in VH** with a
`WWW` run at 39-41. Both directions add oxidation-driven unfolding routes into aggregation.

### 6. Shared liabilities nobody could fix
Every candidate keeps the parental CDR-L1 `DYDGDSY` (DG isomerisation + DS) and CDR-L3
`QQSHEDPYT` (D-P clip site, IMGT 114-115). These are CDR-locked in a framework-only
campaign and were correctly acknowledged rather than fixed — but they mean the whole panel
shares a fragmentation and an isomerisation hotspot, and `n_liabilities ≈ 10-11` for
everything is dominated by them. **The column has no discriminating power across this set.**

### 7. Minor
* **D01** carries **H120 Q→P** in FR4. Every human IGHJ encodes W-G-Q/R/K-G at 118-121;
  Pro at 120 is in no human J gene, in a structurally constrained strand.
* **D25** has H120 Q→T (same position, milder).
* ABB model confidence degrades monotonically with mutation load (parental 0.164 →
  D20 0.326). All are still well under the 1 Å per-residue accuracy bar, so this is a
  relative signal about how canonical each fold is, not a failure.

## Where sequence and table disagree — summary

| candidate | table says | sequence/structure says |
|---|---|---|
| **L_HC_0** | 11 muts, risk `0/0/4`, all-green, CNN_P 0.991 | Y→R on an exposed 0.818-probability paratope residue; highest PSH in the set |
| **C16** | `n_liabilities` **10**, the lowest in `close` | new framework Asp-Pro clip site the tool cannot see; worst p-IgGen of all 20 |
| **C17, D37** | `n_liabilities` 11, unchanged | each gained a framework Asn-Gly deamidation site |
| **D28, D02, D01** | `0 CDR edits`, all-green, CNN_P ≥ 0.984 | −65 Å³ cavity under all three heavy CDRs; +1 buried Met |
| **D40** | `0 CDR edits`, all-green | +114 Å³ over-packing under CDR-H3; `WWW` run |
| **D34, D20, D25** | all-green, CNN_P ≥ 0.989 | buried F87 deleted (−101 Å³) with no back-mutation |

## Bottom line

The `alternative` set (v03, v06, v09, v14, v35) wins all three rankings, because it is the
only group that changed almost nothing structural — 3-6 solvent-exposed framework
mutations each, zero buried CDR-scaffold changes, zero paratope contact. **L_HC_0 is the
exception within that set and should not be treated as a peer of the other five.**

Of the `close` set, **C15** is the safest on all three axes and **C16 is the one to drop**.
Of the `diverse` set, **D37 and D34** are the least structurally compromised, though D37
carries the new NG and the highest hydrophobic patch; **D25, D40 and D02 are the weakest
overall**.

Every judgement above is a proxy. Ranking 1 should be settled by a small-scale expression
titre run, Ranking 2 by SPR/BLI against IgE, and Ranking 3 by SEC ± a thermal/low-pH stress
arm — the DP and NG findings in particular are cheap to confirm by peptide mapping.
