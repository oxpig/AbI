"""AbLang — antibody language model, single-chain, germline-focused."""


def execute_ablang_restore(sequence: str, chain_type: str = "heavy", mask_positions: list = None,
                           device: str = None) -> dict:
    """Restore missing residues or predict alternatives using AbLang (germline-focused, single-chain).

    device: None picks cuda when available (upstream defaults to cpu). Pass "cpu"
        to keep the ~343 MB chain model off a contended GPU.
    """
    try:
        import ablang

        if chain_type.lower() not in ("heavy", "light"):
            return {"success": False, "error": f"chain_type must be 'heavy' or 'light', got '{chain_type}'"}

        import torch as _torch
        if device is None:
            device = 'cuda' if _torch.cuda.is_available() else 'cpu'
        model = ablang.pretrained(chain_type.lower(), device=device)
        model.freeze()

        # If mask_positions provided, replace those positions with '*'
        if mask_positions:
            seq_list = list(sequence)
            for pos in mask_positions:
                idx = pos - 1  # Convert 1-indexed to 0-indexed
                if 0 <= idx < len(seq_list):
                    seq_list[idx] = '*'
            masked_seq = ''.join(seq_list)
        else:
            masked_seq = sequence

        # Count masked positions
        n_masked = masked_seq.count('*')

        # Restore
        restored = model([masked_seq], mode='restore')
        restored_seq = restored[0] if hasattr(restored, '__getitem__') else str(restored)

        # Get likelihoods for masked positions
        likelihoods_raw = model([masked_seq], mode='likelihood')

        # Build per-position likelihoods for masked residues
        #
        # Two things here are easy to get wrong, and both silently scramble the
        # output rather than raising:
        #   1. Column order. mode='likelihood' returns AbLang(tokens)[:, :, 1:21],
        #      so column j is token j+1. AbLang's token order is MRHKDESTNQCGPAVIFYWL,
        #      NOT alphabetical — we read it off the tokenizer rather than hardcoding.
        #   2. Row offset. The tokenizer prepends a '<' start token, so residue i of
        #      the sequence lives at row i+1.
        # The tensor is raw logits (no softmax is applied upstream), so we normalise
        # over the 20 amino-acid columns to report an actual probability.
        residue_likelihoods = []
        likelihood_error = None
        if n_masked > 0 and likelihoods_raw is not None:
            try:
                import numpy as np

                lik = likelihoods_raw
                if hasattr(lik, 'detach'):
                    lik = lik.detach().cpu().numpy()

                n_cols = lik.shape[2] if lik.ndim == 3 else lik.shape[-1]
                vocab_to_aa = model.tokenizer.vocab_to_aa
                # Column j of the sliced tensor corresponds to token j+1.
                vocab = [vocab_to_aa[j + 1] for j in range(n_cols)]

                # Rows are ['<'] + residues + ['>'], so residue i is at row i+1.
                expected_rows = len(masked_seq) + 2
                if lik.shape[1] != expected_rows:
                    raise ValueError(
                        f"unexpected likelihood shape {lik.shape}: expected "
                        f"{expected_rows} rows for a {len(masked_seq)}-residue sequence"
                    )

                for i, ch in enumerate(masked_seq):
                    if ch != '*':
                        continue
                    row = i + 1
                    logits = lik[0, row].astype(np.float64)
                    probs = np.exp(logits - logits.max())
                    probs /= probs.sum()
                    top_indices = np.argsort(probs)[-5:][::-1]
                    top5 = [{"aa": vocab[j],
                             "probability": round(float(probs[j]), 4)}
                            for j in top_indices]
                    residue_likelihoods.append({
                        "position": i + 1,
                        "original": "*",
                        "restored_to": restored_seq[i] if i < len(restored_seq) else "?",
                        "top_predictions": top5
                    })
            except Exception as e:
                # Likelihoods are optional — restoration still works — but surface
                # the reason instead of silently returning an empty list.
                residue_likelihoods = []
                likelihood_error = f"{type(e).__name__}: {e}"

        result = {
            "success": True,
            "chain_type": chain_type.lower(),
            "device": device,
            "input_sequence": masked_seq,
            "restored_sequence": restored_seq,
            "positions_restored": n_masked,
            "residue_likelihoods": residue_likelihoods
        }
        if likelihood_error:
            result["likelihood_error"] = likelihood_error
        return result

    except ImportError:
        return {"success": False, "error": "AbLang not installed. Install with: pip install ablang"}
    except Exception as e:
        return {"success": False, "error": str(e)}
