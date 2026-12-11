---
name: ab-opt-validate
description: >-
  Validate antibody input at the start of the gated optimization workflow (Step
  1), before humanization or any developability tool. Use when the user asks to
  optimize / humanize / improve an antibody and the sequences have not yet been
  checked, or whenever numbering / chain-type / species needs to be
  confirmed on a candidate. Numbers each chain with anarcii_number and takes
  species / germline from anarci_number, interprets the
  result, stops on non-antibody / TCR / same-type inputs, restores incomplete
  sequences, and writes the validated chains + gate evidence to
  state.json["gates"]["validate"].
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Step 1 — Validate input

First gate of the gated optimization workflow (spine in `abi_reference.md`).
Nothing downstream runs until both chains are confirmed to be antibody variable
domains. Governed by Core Principle #3 (Validate Everything).

## Procedure

**`anarcii_number` is the numbering authority here — run it on both chains
first.** It is the alignment-free ML numbering, and it numbers what v1 rejects:
nanobodies, VNARs, TCRs, truncated and engineered scaffolds. A campaign that
stops at Step 1 because v1 could not align the input is a campaign stopped for
the wrong reason.

**Then run `anarci_number` on both chains as well, for `species` and
`germlines` only** — ANARCII returns neither, and Step 2 needs both. It costs
under a second per chain. ANARCII takes ~14 s per chain, so expect Step 1 to
take half a minute on a pair; say so once and move on.

Where the two disagree on `chain_type`, `is_antibody` or `sequence_quality`,
**ANARCII decides** and the disagreement goes in the gate's `notes`.

- **STOP** if ANARCII's `is_antibody=false` — tell user: "Not a valid antibody variable domain"
- **STOP** if chain_type is A or B — it's a TCR, antibody tools cannot be used
- If `sequence_quality="INCOMPLETE"` — use `ablang_restore` to fill missing residues, then re-validate
- If both chains are the same type, flag the mismatch
- Note chain types (H, K, L) and species
- If only heavy chain provided, generate light chains with `run_lichen`, if only light chain provided, generate heavy chains with `run_piggen`

**A heavy chain that may be single-domain.** ANARCII numbers a VHH or VNAR as
`chain_type: "H"`, indistinguishable from a conventional VH, and says so in
`note`. When that note is present and the input could be camelid or shark,
re-run with `seq_type="vhh"` to confirm before carrying "heavy chain" forward —
v1 will meanwhile report a confident human/mouse germline for a nanobody,
which is wrong rather than merely absent.

## Reading the result

ANARCII returns: `is_antibody`, `chain_type`, `cdrs`, `sequence_quality`,
`score`, `note`. ANARCI v1 adds the two it does not have: `species` and
`germlines`.

- **`is_antibody`** — the hard gate. `false` → not a variable domain, STOP.
  Read it off ANARCII: v1 returning `false` means only that its HMMs could not
  align the sequence.
- **`chain_type`** — `H` (heavy), `K` (kappa light), `L` (lambda light), or
  `A`/`B` (TCR α/β → STOP). Both tools distinguish kappa (`K`) from lambda
  (`L`) from the numbering itself; this is the authoritative light-subtype call.
  Note it — later humanness scoring should target the matching light locus.
  (Hu-mAb's *own* kappa/lambda classifier can mislabel kappa as lambda in score
  mode — trust ANARCI's `chain_type` over Hu-mAb's family call. See the Hu-mAb
  tool NOTE in the reference.)
- **`species`** — human / mouse / etc., **from v1 only**. A non-human species is
  expected input for a humanization campaign; it is context, not a stop
  condition. Upstream does not recommend ANARCI as a primary species annotation
  tool, and on a single-domain chain it is simply wrong — report it as an
  indication.
- **`cdrs`** — the annotated CDR loops. Record them; every later phase protects
  these (Core Principle #1). IMGT CDR bounds are in the reference's "CDR & IMGT
  Positions" table.
- **`germlines`** — the closest germline V-gene call, **from v1 only**, advisory
  for humanization V-gene targeting in Step 2.
- **`sequence_quality`** — `INCOMPLETE` means missing/truncated residues; restore
  with `ablang_restore` (mark gaps with `*`) and re-number before proceeding.
  Never pass an INCOMPLETE chain forward. Take this from ANARCII: v1 leaves it
  `null` on inputs it numbers without comment, so an absent value there is not
  a clean bill of health.

## Exit gate

Before returning to the spine (Step 2 Humanize), confirm and write to
`state.json["gates"]["validate"]`:

```json
"validate": {
  "numbered_by": "anarcii",
  "is_antibody": true,
  "chains": {"H": {"chain_type": "H", "species": "...", "sequence_quality": "COMPLETE"},
             "L": {"chain_type": "K|L", "species": "...", "sequence_quality": "COMPLETE"}},
  "restored": false,
  "generated_missing_chain": false,
  "notes": "any flags (species mismatch, chain-type mismatch, restoration done)"
}
```

Do NOT advance to Step 2 unless both chains are confirmed antibody variable
domains (or the missing chain was generated) and neither is INCOMPLETE.

Then hand back to the spine for the **Phase checkpoint** — present the summary +
this gate object to the user and await approval — unless
`intake_config["phase_checkpoints"] == false`.
