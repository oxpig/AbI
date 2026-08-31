"""AbLang2 — paired (VH/VL) antibody language model, NGL-focused."""


def execute_ablang2_score(heavy: str = None, light: str = None, mask_positions_heavy: list = None,
                          mask_positions_light: list = None) -> dict:
    """Score/restore VH/VL sequences using AbLang2 (NGL-focused).

    Pass heavy, light, or both — AbLang2 accepts a single chain (upstream leaves
    the missing side as an empty string). Sequences go through the documented
    `model(seqs, mode=...)` entry point, which adds the <>/| boundary tokens.

    Two modes:
    - No mask_positions: scoring mode — returns pseudo_log_likelihood (overall score),
      confidence score, and per-residue probabilities for all positions.
    - With mask_positions: restore mode — fills masked positions with best predictions
      and returns per-position likelihoods at masked sites.
    """
    try:
        import ablang2
        import numpy as np

        heavy = heavy or ""
        light = light or ""
        if not heavy and not light:
            return {"success": False, "error": "Provide at least one of heavy / light"}

        _device = 'cuda'
        try:
            import torch
            if not torch.cuda.is_available():
                _device = 'cpu'
        except Exception:
            _device = 'cpu'

        model = ablang2.pretrained(model_to_use='ablang2-paired', random_init=False, ncpu=1, device=_device)

        has_masks = bool(mask_positions_heavy) or bool(mask_positions_light)

        # Build paired sequence (with masks if specified)
        heavy_seq = list(heavy)
        light_seq = list(light)
        if mask_positions_heavy:
            for pos in mask_positions_heavy:
                idx = pos - 1
                if 0 <= idx < len(heavy_seq):
                    heavy_seq[idx] = '*'
        if mask_positions_light:
            for pos in mask_positions_light:
                idx = pos - 1
                if 0 <= idx < len(light_seq):
                    light_seq[idx] = '*'

        heavy_masked = ''.join(heavy_seq)
        light_masked = ''.join(light_seq)
        seqs = [[heavy_masked, light_masked]]
        chains = ("H" if heavy_masked else "") + ("L" if light_masked else "")

        # Token index of each chain's first residue in the formatted string
        # ("<H>|<L>", "<H>|" or "|<L>"), which is what mode='probability' indexes.
        heavy_offset = 1 if heavy_masked else None
        light_offset = (len(heavy_masked) + 4) if (heavy_masked and light_masked) else (2 if light_masked else None)

        def _split_formatted(s):
            h, _, l = str(s).partition('|')
            return h.replace('<', '').replace('>', ''), l.replace('<', '').replace('>', '')

        if has_masks:
            # ---- RESTORE MODE: fill masked positions ----
            restored_seqs = model(seqs, mode='restore')
            restored_heavy, restored_light = (
                _split_formatted(np.asarray(restored_seqs).ravel()[0])
                if restored_seqs is not None and len(restored_seqs) > 0
                else (heavy_masked, light_masked)
            )

            # Get per-position likelihoods at masked sites using probability mode
            residue_info = {"heavy": [], "light": []}
            try:
                prob_results = model(seqs, mode='probability')
                if prob_results is not None and len(prob_results) > 0:
                    prob_matrix = np.asarray(prob_results[0])  # shape: (n_tokens, 26)
                    aa_to_token = model.tokenizer.aa_to_token
                    standard_aas = [aa for aa in aa_to_token if aa.isalpha() and len(aa) == 1 and aa.isupper()]

                    for chain_name, masked, offset in [("heavy", heavy_masked, heavy_offset),
                                                       ("light", light_masked, light_offset)]:
                        if offset is None:
                            continue
                        for i, ch in enumerate(masked):
                            if ch == '*':
                                tok_idx = offset + i
                                if tok_idx < prob_matrix.shape[0]:
                                    aa_probs = []
                                    for aa in standard_aas:
                                        tok_id = aa_to_token[aa]
                                        aa_probs.append((aa, float(prob_matrix[tok_idx, tok_id])))
                                    aa_probs.sort(key=lambda x: x[1], reverse=True)
                                    residue_info[chain_name].append({
                                        "position": i + 1,
                                        "top_predictions": [{"aa": a, "score": round(s, 4)} for a, s in aa_probs[:5]]
                                    })
            except Exception:
                pass

            return {
                "success": True,
                "mode": "restore",
                "chains": chains,
                "heavy_input": heavy_masked,
                "light_input": light_masked,
                "restored_heavy": restored_heavy,
                "restored_light": restored_light,
                "positions_restored_heavy": heavy_masked.count('*'),
                "positions_restored_light": light_masked.count('*'),
                "residue_likelihoods": residue_info,
                "sequence_length": len(heavy) + len(light)
            }

        else:
            # ---- SCORING MODE: evaluate sequence naturalness ----
            # Pseudo-log-likelihood: overall sequence score (higher = more natural)
            pll = model(seqs, mode='pseudo_log_likelihood')
            pll_score = float(np.asarray(pll).ravel()[0]) if pll is not None and len(pll) > 0 else None

            # Confidence: fast approximation (single forward pass)
            conf = model(seqs, mode='confidence')
            conf_score = float(np.asarray(conf).ravel()[0]) if conf is not None and len(conf) > 0 else None

            # Per-residue probabilities
            prob_results = model(seqs, mode='probability')
            residue_probs = {"heavy": [], "light": []}
            if prob_results is not None and len(prob_results) > 0:
                prob_matrix = np.asarray(prob_results[0])  # (n_tokens, 26)
                aa_to_token = model.tokenizer.aa_to_token

                for chain_name, seq, offset in [("heavy", heavy, heavy_offset),
                                                 ("light", light, light_offset)]:
                    if offset is None:
                        continue
                    for i, aa in enumerate(seq):
                        tok_idx = offset + i
                        if tok_idx < prob_matrix.shape[0]:
                            tok_id = aa_to_token.get(aa, -1)
                            true_prob = float(prob_matrix[tok_idx, tok_id]) if tok_id >= 0 else 0.0
                            # Get top prediction
                            top_idx = int(np.argmax(prob_matrix[tok_idx]))
                            top_aa = {v: k for k, v in aa_to_token.items()}.get(top_idx, '?')
                            top_prob = float(prob_matrix[tok_idx, top_idx])
                            residue_probs[chain_name].append({
                                "position": i + 1,
                                "residue": aa,
                                "probability": round(true_prob, 4),
                                "top_predicted": top_aa,
                                "top_probability": round(top_prob, 4)
                            })

            return {
                "success": True,
                "mode": "score",
                "chains": chains,
                "heavy_input": heavy,
                "light_input": light,
                "pseudo_log_likelihood": pll_score,
                "confidence": conf_score,
                "residue_probabilities": residue_probs,
                "sequence_length": len(heavy) + len(light)
            }

    except ImportError:
        return {"success": False, "error": "AbLang2 not installed. Install with: pip install ablang2"}
    except Exception as e:
        return {"success": False, "error": str(e)}
