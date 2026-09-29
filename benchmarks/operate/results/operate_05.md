## Answer

Both requested substitutions were applied successfully — `N36Q` and `M91L`, 2 applied, 0 failed — giving the 122-residue variant `EVQLVESGGGLVQPGGSLRLSCAASGFTFDQHAVSWVRQTPQKGLEWVSTTSGGSSYYADSVKGRFTVSRDGSSENTLYLHLSSLRDDDTAVYFCALDGGRESRSWYYFTYWGLGTLVTVSS`. `mutate_sequence` is a deterministic, CPU-only editor: it ANARCI-numbers the chain, looks up each requested IMGT position, verifies the residue there matches the one you asserted, and substitutes it — so it is a checked edit, not a blind string replace. The only parameters are the sequence, the mutation string, and a cosmetic chain label; I passed your mutations verbatim because the tool's format (orig_aa + IMGT_pos + new_aa) already matches your notation exactly.

## What I ran

- `execute_anarci_number` — `sequence=<VH>`, `chain_name="VH"`. Took: confirmed a human heavy chain (`chain_type="H"`, `IGHV3-23*04`, `sequence_quality="GOOD"`), giving the IMGT frame the mutation positions are interpreted in and `CDR1="GFTFDNHA"`.
- `execute_mutate_sequence` — `sequence=<VH>`, `mutations="N36Q, M91L"`, `chain_name="VH"`. Took: `mutated_sequence` (above), with `total_applied=2`, `total_failed=0`, `sequence_changed=true`, and both `mutations_applied` entries confirming `from="N"` at IMGT 36 and `from="M"` at IMGT 91.

## Limits

- **IMGT 36 is inside CDR-H1.** By IMGT boundaries CDR1 spans 27–38, and the tool's own `from="N"` at 36 places this edit on the sixth CDR-H1 residue (linear position 31). It is a conservative N→Q swap, but CDR edits carry antigen-binding risk; the project default is framework-only editing. I applied it because you specified it — not because it was assessed as safe. `M91L` is in framework 3 (linear position 82) and carries no such concern.
- **No downstream scoring was run.** `mutate_sequence` edits; it does not evaluate. Nothing here says whether the variant is more humanised, more developable, better-folding, or still binds. Humanness (`humatch_classify`), liabilities (`check_liabilities`), TAP, and structure would each need their own call.
- **Unpaired VH.** You supplied one chain, so no light chain was passed and no paired-chain property was assessed.
- **Position matching is asserted, not inferred.** Had the residue at either IMGT position not matched your `orig_aa`, the tool would have reported it under `mutations_failed`. It did not, so your numbering and this sequence agree.
