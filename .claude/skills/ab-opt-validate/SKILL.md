---
name: ab-opt-validate
description: >-
  Validate antibody input at the start of the gated optimization workflow (Step
  1), before humanization or any developability tool. Use when the user asks to
  optimize / humanize / improve an antibody and the sequences have not yet been
  checked, or whenever ANARCI numbering / chain-type / species needs to be
  confirmed on a candidate. Runs anarci_number on each chain, interprets the
  result, stops on non-antibody / TCR / same-type inputs, restores incomplete
  sequences, and writes the validated chains + gate evidence to
  state.json["gates"]["validate"].
---

**Before anything else, load the `ab-conduct` skill** if you have not already: it carries AbAI's operating rules -- present a plan and get approval before running any tool, show the user the non-trivial parameters you chose, and keep `state.json` current. Those rules apply to this phase too.

# Step 1 — Validate input

First gate of the gated optimization workflow (spine in `abai_reference.md`).
Nothing downstream runs until both chains are confirmed to be antibody variable
domains. Governed by Core Principle #3 (Validate Everything).

## Procedure

Run `anarci_number` on both chains.
- **STOP** if `is_antibody=false` — tell user: "Not a valid antibody variable domain"
- **STOP** if chain_type is A or B — it's a TCR, antibody tools cannot be used
- If `sequence_quality="INCOMPLETE"` — use `ablang_restore` to fill missing residues, then re-validate
- If both chains are the same type, flag the mismatch
- Note chain types (H, K, L) and species
- If only heavy chain provided, generate light chains with `run_lichen`, if only light chain provided, generate heavy chains with `run_piggen`

## Reading the `anarci_number` result

`execute_anarci_number` returns: `is_antibody`, `chain_type`, `species`, `cdrs`,
`germlines`, `sequence_quality`.

- **`is_antibody`** — the hard gate. `false` → not a variable domain, STOP.
- **`chain_type`** — `H` (heavy), `K` (kappa light), `L` (lambda light), or
  `A`/`B` (TCR α/β → STOP). ANARCI distinguishes kappa (`K`) from lambda (`L`)
  from the numbering itself; this is the authoritative light-subtype call.
  Note it — later humanness scoring should target the matching light locus.
  (Hu-mAb's *own* kappa/lambda classifier can mislabel kappa as lambda in score
  mode — trust ANARCI's `chain_type` over Hu-mAb's family call. See the Hu-mAb
  tool NOTE in the reference.)
- **`species`** — human / mouse / etc. A non-human species is expected input for
  a humanization campaign; it is context, not a stop condition.
- **`cdrs`** — the annotated CDR loops. Record them; every later phase protects
  these (Core Principle #1). IMGT CDR bounds are in the reference's "CDR & IMGT
  Positions" table.
- **`germlines`** — the closest germline V-gene call, advisory for humanization
  V-gene targeting in Step 2.
- **`sequence_quality`** — `INCOMPLETE` means missing/truncated residues; restore
  with `ablang_restore` (mark gaps with `*`) and re-run `anarci_number` before
  proceeding. Never pass an INCOMPLETE chain forward.

## Exit gate

Before returning to the spine (Step 2 Humanize), confirm and write to
`state.json["gates"]["validate"]`:

```json
"validate": {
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
