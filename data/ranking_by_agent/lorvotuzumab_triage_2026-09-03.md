# Lorvotuzumab candidate triage

**Anti-CD56 · 18 selected primaries · expression, antigen binding, predicted size-variant content**

Source: `experimental_seq_final_selection_v260708/Lorvotuzumab/selected-alternative.csv`, rows where `role`
begins "Selected" (6 alternative, 4 close, 8 diverse), plus the therapeutic and humanised references.
Campaign records: `AbAI_campaign_records/Lorvotuzumab/`.

None of the columns in the selection table measures any of the three properties. Every ranking below is built
from the sequences; the tabulated metrics are used as corroboration or as explicitly named proxies, never as
the basis of a ranking on their own.

Published report: https://claude.ai/code/artifact/65e3321b-660a-4b2e-b7c7-20a1cf2691c5

---

## Read this first — two things in the table are not what they look like

**The two mutation-count columns use different references.** `n_mut_vs_parental` counts against the *murine*
parental; `n_mut_vs_therapeutic` counts against the therapeutic. Those two sequences are **26 mutations apart**.
C6 at "15" is 20 mutations from the therapeutic; case15alt_v35 at "12" is 36 from the murine parental. The
mutation budget is not comparable across campaign modes.

**"CDRs preserved" is true under IMGT only.** All four campaigns used IMGT CDR definitions, and under IMGT the
CDRs are byte-identical in all 18 — verified position-by-position across all 40 chains. Under Kabat, **14 of 18
change between 1 and 7 CDR residues**, including H34 and L34, both antigen-contact positions under the MacCallum
contact definition.

---

## Rankings

Full per-candidate reasoning, evidence source and confidence: `rankings.csv` / `rankings.md`.

**Expression**

`v05 > v30 > v03 > v13 > v06 > hv3_kv3_v02 > alt25_03 > hv3_kv3_v08 > C6 > close_18 > D1 > close_05 >
hv4_kv1_w03 > hv4_kv3_v12 > rdiv_20 > rdiv_24 > hv1_kv1_s05 ≈ case15alt_v35`

Ordered by framework coherence, canonical-class match, count of truly de novo residues (absent from every human
germline *and* from the murine parental), fold-motif integrity, and distance from a molecule with demonstrated
manufacturability. The alternative set leads because it barely moves. The hv3_kv3 trio ranks well on framework
quality — coherent IGHV3-48 + IGKV3-11 grafts with zero de novo residues — and is penalised only for the
canonical mismatch. Ranks 17 and 18 are a practical tie; separating them needs an expression run.

**Antigen binding**

`v05 > v30 > v03 > v13 > v06 > v35 > C6 > hv3_kv3_v02 > alt25_03 > D1 > hv3_kv3_v08 > close_18 > close_05 >
rdiv_20 > rdiv_24 > hv4_kv3_v12 > hv4_kv1_w03 > hv1_kv1_s05`

Ordered by changes at Kabat and contact-definition CDR residues, Vernier support for the CDR loops, VH–VL
interface repacking, canonical-class compatibility, and distance from the clinical therapeutic. The top three
touch no CDR, Vernier or interface position under any definition. Note v35 ranks sixth — its problems are
folding, not binding.

**Predicted stability (low size-variant content)**

`v05 > v30 > v03 > v06 > hv3_kv3_v08 > hv3_kv3_v02 > alt25_03 > C6 > v13 > close_18 > D1 > hv4_kv1_w03 >
close_05 > hv4_kv3_v12 > rdiv_20 > rdiv_24 > v35 > hv1_kv1_s05`

No candidate carries a free cysteine, an N-glycosylation sequon or an Asp-Pro clip site; every chain has exactly
two cysteines. The chemical routes to fragmentation are absent across the board, so this ranks on VH–VL pairing
integrity, β-strand and turn integrity, unsupported loop segments as aggregation nuclei, and colloidal
properties. v13 drops to 9th purely on net charge (+2, joint-lowest); close_05 has the highest hydrophobic patch
of all 18.

---

## Issues

### Critical — hv1_kv1_s05 puts a proline at the VH–VL interface core

Kabat H45 is one of the conserved hydrophobic pins packing VH against VL. Every human IGHV germline carries
leucine there, including IGHV1-3*01, the framework this candidate was grafted onto. The murine parental has
leucine too, so the proline is de novo — introduced by the framework masking step, not inherited.

```
therapeutic   WVRQAPGKG L EWVA
IGHV1-3*01    WVRQAPGQR L EWMG
hv1_kv1_s05   WVRQAPGQG P EWMG
              Kabat 36-49, the FR2 strand forming the VH-VL interface
```

TAP all-green, every humanness gate passed, and the table shows `1/1/46` — one interface flag, indistinguishable
from a benign surface swap. The numbers look good; the sequence does not.

### Critical — preserving the CDRs while switching germline is what creates the problem

Lorvotuzumab's CDR-L1 is 11 residues (IMGT) — the long loop kappa-2 frameworks evolved to support. Every diverse
candidate was moved onto a kappa-1 or kappa-3 framework whose germline CDR-L1 is 6 residues. The loop was
preserved exactly; the scaffold that fixes its conformation was replaced.

| Germline | IMGT CDR-L1 length | |
|---|---|---|
| IGKV2-30*01 | 11 | parental class, matched |
| IGKV2-29*02 | 11 | close_05, matched |
| IGKV2-24*01 | 11 | close_18, matched |
| IGKV3-11*01 | 6 | five residues short |
| IGKV1-16*01 | 6 | five residues short |

The two hv4 candidates carry the same problem on the heavy chain: an 8-residue CDR-H2 on IGHV4-4*08, whose
germline CDR-H2 is 7. **hv4_kv3_v12 and hv4_kv1_w03 are mismatched on both chains simultaneously.** Canonical
loop conformation is set by length *and* by framework residues at L2, L25, L29, L33 and L71 — an identical CDR
sequence on the wrong scaffold is not the same paratope.

Affects: hv3_kv3_v02, hv3_kv3_v08, hv3_kv3_alt25_03, hv4_kv3_v12, hv4_kv1_w03, hv1_kv1_s05, rdiv_20, rdiv_24.

### Critical — case15alt_v35 dismantles a framework that was already perfect

The therapeutic's FR-H1 is an exact byte-for-byte match to IGHV3-30*03 germline. This candidate rewrites seven of
its seventeen positions, to fix a charge patch that is not in FR1.

```
IGHV3-30*03   QVQLVESGGGVVQPGRS
therapeutic   QVQLVESGGGVVQPGRS   <- identical to germline
case15alt_v35 EVQLLQVGVGVIPPGRS   <- 7 changes
```

G9V breaks the G8-G9-G10 turn joining strands A and A′; Q13P creates a P13-P14 di-proline in the A′ strand.
A80P adds a third proline in the light-chain FR-L3 β-strand. Two engineered prolines in β-structure plus a broken
FR1 turn — on a candidate whose row reads TAP 17/18 green, 12 mutations, 10 liabilities, all unremarkable.

### Structural — the TAP flag was never fixed, it was masked

The PPC amber flag traces to the arginine/lysine cluster inside CDR-H3 (`ARMRKGYAMDY`). CDRs were locked, so no
campaign could remove it. The close campaign's own log records that neutralising *all eighteen* framework lysines
and arginines still left the flag amber, because the residual charge is the CDR-H3 cluster itself.

Every fix therefore works by compensation, not removal — V2D placing an aspartate 3.25 Å from the cluster, E34A
stripping a charge from CDR-L1, or a wholesale framework swap that changes the local charge context. All three
put the fix next to the paratope, which is where an antigen's own complementary charge would bind.

**TAP-green is not evidence the liability was resolved.** In the diverse campaign it is not even evidence of a
fix: the log shows the closest-to-parental lineage was *dropped from generation* for failing to reach all-green,
and the pool was built only from seeds that were already green. Greenness there is a property of the starting
framework, selected for rather than achieved.

### Selection — lower-risk alternatives existed and were not the ones selected

close_18 and close_05 both carry E34A, which the campaign measured and flagged as a load-bearing CDR-proximal
binding risk. The same campaign ran a reversion sweep and identified `close_11` and `close_14`, which revert to
parental glutamate and still pass all-green with every humanness gate above 0.8. Neither appears in the final
selection. That campaign's *hard* substitution-validation gate returned zero candidates — everything in the close
and diverse sets passed on the soft gate only.

### Chemistry — the real liabilities are in the CDRs, and none were touched

The parental CDR-L1 carries a D-G isomerisation motif and an asparagine deamidation site (`…HS**DG****NT**YLE…`).
Both sit in the antigen-contact loop, both are potency-loss-on-storage risks, and both survive unchanged in all
18 — a direct consequence of locking the CDRs. This is why `n_liabilities` sits flat at 9–11 across the set: it
is dominated by motifs nobody was permitted to fix, so the column does not discriminate between candidates.

Two candidates trade one oxidation site for another rather than removing it: M34W and M34I replace the CDR-H1
methionine with a tryptophan or isoleucine at an antigen-contact position. rdiv_20, rdiv_24 and hv1_kv1_s05 end
up with *more* methionines than the parental, not fewer.

### Reassuring — what is genuinely clean

- **No free cysteines.** Exactly two per domain in all 20 sequences — no covalent-dimer route to HMW.
- **No N-glycosylation sequons** introduced anywhere, including in the heavily-mutated diverse candidates.
- **No Asp-Pro clip sites.** The acid-labile fragmentation route to LMW species is absent throughout.
- **The alternative set is genuinely conservative.** case15alt_v03 and v30 carry zero de novo residues.
- **The IMGT CDR-preservation claim is exactly true**, verified position-by-position across all 40 chains.

---

## Provenance

| Judgement | Source |
|---|---|
| Kabat vs IMGT CDR violations; Vernier, interface and conserved-anchor roles | Sequence — ANARCI dual-scheme numbering, index-aligned |
| De novo vs murine-reversion classification | Sequence — every human IGHV/IGKV/IGLV + J germline at each IMGT position |
| Canonical-class mismatch (CDR-L1 and CDR-H2 lengths) | Sequence — germline loop lengths vs the actual grafted loops |
| Fold-motif integrity, prolines, turn glycines, charge, hydrophobic patch, sequons, free Cys, clip sites | Sequence — direct scans, not from any tool |
| Liability motif identities | Tool — `check_liabilities`, confirming the table's counts |
| PPC mechanism; dropped lineage; E34A reversion sweep; CNN_L 0.824 | Campaign optimization logs, not the table |
| V-gene identity %, SPACE2 cluster, TAP green counts, itf/cdr/gen risk triples | Table — corroboration only |

---

## Method note

Chains were aligned by sequence index, not by numbering key. ANARCI places a spurious gap at position 21 in the
murine kappa-2 lineage, putting the conserved cysteine at L24 instead of L23; comparing by numbering key silently
produces roughly 89 phantom mutations per light chain. All eight conserved anchors (H C22/W36/C92/W103,
L C23/W35/C88/F98) were validated before any comparison. Logged to `lessons.json`.

Germline support was scored against V **and** J germlines — a V-only reference falsely flags every FR4 position
as novel.

**Not done:** `predict_structure` on representatives to test the L45P and M34W calls directly rather than
inferring them from position lists. That would settle the interface question in about ten minutes.

## Files

| File | Contents |
|---|---|
| `rankings.csv` / `rankings.md` | One row per candidate: three ranks, reason, evidence source, confidence |
| `analysis/mutation_map.csv` | Every mutation, every candidate, classified by structural role |
| `analysis/germline_support.csv` | Germline-supported vs novel counts per candidate |
| `analysis/novel_residues.csv` | Novel residues, with de novo vs murine-reversion flag |
| `analysis/liabilities_and_scans.csv` | check_liabilities output plus sequons, free Cys, clip sites, charge, patch, motif integrity |
| `analysis/*.py` | The four scripts that produced the above |
| `report/lorvotuzumab_triage.html` | Published report source |
| `state.json` | Run state, decisions and headline findings |
