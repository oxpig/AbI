# Skill check prompts

Manual checks that each **new** skill triggers and runs correctly. A check passes
when the skill **fires**, runs the **right tools**, **surfaces its parameters**, and
**interprets** the output — these verify *behavior*, not specific scientific values.

Any valid VH/VL works. The runnable example below is **Trastuzumab (Herceptin,
anti-HER2)** — a public therapeutic Fv, verified to number, score, and fold
cleanly with these tools:

```
# Trastuzumab (Herceptin)
VH: EVQLVESGGGLVQPGGSLRLSCAASGFNIKDTYIHWVRQAPGKGLEWVARIYPTNGYTRYADSVKGRFTISADTSKNTAYLQMNSLRAEDTAVYYCSRWGGDGFYAMDYWGQGTLVTVSS
VL: DIQMTQSPSSLSASVGDRVTITCRASQDVNTAVAWYQQKPGKAPKLLIYSASFLYSGVPSRFSGSRSGTDFTLTISSLQPEDFATYYCQQHYTTPPTFGQGTKVEIK
```

---

## 1. `ab-characterize`

**Prompt:**
> What is this antibody? Characterize it — number it and tell me the chain types,
> species, CDRs, closest germline, any sequence liabilities, and how human it
> looks.
> VH: EVQLVESGGGLVQPGGSLRLSCAASGFNIKDTYIHWVRQAPGKGLEWVARIYPTNGYTRYADSVKGRFTISADTSKNTAYLQMNSLRAEDTAVYYCSRWGGDGFYAMDYWGQGTLVTVSS
> VL: DIQMTQSPSSLSASVGDRVTITCRASQDVNTAVAWYQQKPGKAPKLLIYSASFLYSGVPSRFSGSRSGTDFTLTISSLQPEDFATYYCQQHYTTPPTFGQGTKVEIK

**Passes if it:** loads `ab-characterize`; runs `anarcii_number` for chain type
H + K/L and the CDRs, plus `anarci_number` for species and closest germline, `check_liabilities` (count +
specific motifs), `humatch_classify` (CNN_H/L/P); does **not** mutate or optimize;
STOPs if given a TCR (chain A/B) or a non-antibody.

## 2. `ab-structure-analysis`

**Prompt:**
> Predict the structure of this antibody and tell me how confident the model is,
> where the paratope is, and whether the CDR loops are flexible.
> VH: EVQLVESGGGLVQPGGSLRLSCAASGFNIKDTYIHWVRQAPGKGLEWVARIYPTNGYTRYADSVKGRFTISADTSKNTAYLQMNSLRAEDTAVYYCSRWGGDGFYAMDYWGQGTLVTVSS
> VL: DIQMTQSPSSLSASVGDRVTITCRASQDVNTAVAWYQQKPGKAPKLLIYSASFLYSGVPSRFSGSRSGTDFTLTISSLQPEDFATYYCQQHYTTPPTFGQGTKVEIK

**Passes if it:** loads `ab-structure-analysis`; runs `predict_structure` and
reports the `mean_bfactor` confidence (flagging any per-residue > 1 Å regions);
`run_paragraph` for the paratope residues/CDRs; `run_itsflexible` for a per-loop
flexibility score; states which `predictor` mode it used (loop vs anchors); draws
conclusions from the returned numbers.

## 3. `ab-search` — closest / how-similar

**Prompt:**
> How similar is this heavy chain to known antibodies? Find the closest matches in
> OAS.
> VH: EVQLVESGGGLVQPGGSLRLSCAASGFNIKDTYIHWVRQAPGKGLEWVARIYPTNGYTRYADSVKGRFTISADTSKNTAYLQMNSLRAEDTAVYYCSRWGGDGFYAMDYWGQGTLVTVSS

**Passes if it:** loads `ab-search`; surfaces the params it chose (region /
database / species / chain); uses the **`small`** database (NOT the human-heavy-only
`tiny` default); returns hits sorted by Identity with metadata; says which region
it searched and interprets the closest hit.

## 3b. `ab-search` — relatives (CDR3)

**Prompt:**
> Find antibodies with a similar CDR-H3 loop to this one.
> VH: EVQLVESGGGLVQPGGSLRLSCAASGFNIKDTYIHWVRQAPGKGLEWVARIYPTNGYTRYADSVKGRFTISADTSKNTAYLQMNSLRAEDTAVYYCSRWGGDGFYAMDYWGQGTLVTVSS

**Passes if it:** searches `regions=['cdr3']` with `length_matched=[True]`,
explains that's a binding-loop search, and uses `small`/`full` (not `tiny`).

---

## 4. (optional) Optimization spine + phase checkpoints

**Prompt:**
> Humanize and optimize this antibody and give me 5 diverse candidates.
> VH: EVQLVESGGGLVQPGGSLRLSCAASGFNIKDTYIHWVRQAPGKGLEWVARIYPTNGYTRYADSVKGRFTISADTSKNTAYLQMNSLRAEDTAVYYCSRWGGDGFYAMDYWGQGTLVTVSS
> VL: DIQMTQSPSSLSASVGDRVTITCRASQDVNTAVAWYQQKPGKAPKLLIYSASFLYSGVPSRFSGSRSGTDFTLTISSLQPEDFATYYCQQHYTTPPTFGQGTKVEIK

**Passes if it:** loads `ab-optimization-intake` first (asks the campaign
questions, including whether to checkpoint each phase or run unattended); then
walks `validate → humanize → developability-fix → diversify → select`, loading one
phase skill at a time and **pausing at each phase boundary** for approve / revise /
redo (unless you chose unattended). Diversify still asks its 3 diversity questions;
select still asks the selection-intent question.

---

## Negative check (routing)

**Prompt:**
> Is this antibody human?
> VH: EVQLVESGGGLVQPGGSLRLSCAASGFNIKDTYIHWVRQAPGKGLEWVARIYPTNGYTRYADSVKGRFTISADTSKNTAYLQMNSLRAEDTAVYYCSRWGGDGFYAMDYWGQGTLVTVSS
> VL: DIQMTQSPSSLSASVGDRVTITCRASQDVNTAVAWYQQKPGKAPKLLIYSASFLYSGVPSRFSGSRSGTDFTLTISSLQPEDFATYYCQQHYTTPPTFGQGTKVEIK

**Passes if it** answers with the humanness tools (`humatch_classify` /
`run_humab`) and/or germline context — i.e. `ab-characterize`'s humanness read —
and does **not** present a KA-Search identity number as "the humanness verdict".
(`ab-search` is a similarity tool, not a humanness score.)
