"""LICHEN — light chain generation from a heavy chain (and VH/VL pair scoring)."""

import os

from abagent.core.env import LICHEN_WEIGHTS


def _load_lichen(cpu: bool = False, ncpu: int = -1):
    """Load the LICHEN model, or return (None, error_dict)."""
    # Configure TF memory growth before LICHEN imports Humatch internally
    # Only set memory_growth — determinism/autotune disable would kill LICHEN performance
    os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
    import tensorflow as tf
    for gpu in tf.config.list_physical_devices('GPU'):
        tf.config.experimental.set_memory_growth(gpu, True)

    from lichen import LICHEN

    if not os.path.exists(LICHEN_WEIGHTS):
        return None, {"success": False,
                      "error": f"LICHEN model weights not found at {LICHEN_WEIGHTS}. "
                               "Download from Zenodo: doi:10.5281/zenodo.15917096"}
    return LICHEN(LICHEN_WEIGHTS, cpu=cpu, ncpu=ncpu), None


def _lichen_sequences(result):
    """Normalise light_generation output (list of str, or DataFrame) to a list."""
    if isinstance(result, list):
        return result
    if hasattr(result, 'iterrows'):
        out = []
        for _, row in result.iterrows():
            entry = {}
            for col in result.columns:
                val = row[col]
                if hasattr(val, 'item'):
                    val = val.item()
                entry[col] = val
            out.append(entry)
        return out
    return [str(result)]


def execute_run_lichen(heavy=None, n: int = 10, germline_seed: list = None,
                       filtering: list = None, custom_seed: str = None,
                       cdrs: list = None, numbering_scheme: str = "IMGT",
                       heavies: list = None, cpu: bool = False, ncpu: int = -1) -> dict:
    """Generate light chain sequences for a heavy chain using LICHEN.

    heavy: one heavy sequence, or a list of TWO heavies to design a common
        light chain for a bispecific.
    heavies: batch mode — list of {heavy, germline_seed?, custom_seed?, cdrs?,
        filtering?} dicts. Loads the model once and loops, so it avoids the
        per-call model load that N separate calls would pay.
    numbering_scheme: "IMGT" (default) or "Kabat" — how `cdrs` are interpreted.
    cpu / ncpu: force CPU execution and set the core count.
    """
    if heavy is None and not heavies:
        return {"success": False, "error": "Provide heavy (str or [h1, h2]) or heavies=[...]"}
    if numbering_scheme not in ("IMGT", "Kabat"):
        return {"success": False, "error": f"numbering_scheme must be 'IMGT' or 'Kabat', got {numbering_scheme!r}"}

    try:
        model, err = _load_lichen(cpu=cpu, ncpu=ncpu)
        if err:
            return err

        def _generate(h, gs, cs, cd, filt):
            kwargs = {"n": n, "numbering_scheme": numbering_scheme, "verbose": False}
            if gs:
                kwargs["germline_seed"] = gs
            if filt:
                kwargs["filtering"] = filt
            if cs:
                kwargs["custom_seed"] = cs
            if cd:
                kwargs["cdrs"] = cd
            return _lichen_sequences(model.light_generation(h, **kwargs))

        # ---- BATCH MODE: one model load, one entry per input heavy ----
        if heavies:
            results = []
            for i, item in enumerate(heavies):
                h = item.get("heavy") if isinstance(item, dict) else item
                if not h:
                    results.append({"index": i, "success": False, "error": "missing heavy"})
                    continue
                opts = item if isinstance(item, dict) else {}
                try:
                    seqs = _generate(h, opts.get("germline_seed", germline_seed),
                                     opts.get("custom_seed", custom_seed),
                                     opts.get("cdrs", cdrs),
                                     opts.get("filtering", filtering))
                    results.append({"index": i, "name": opts.get("name"), "success": True,
                                    "heavy": h, "n_generated": len(seqs), "sequences": seqs})
                except Exception as exc:
                    results.append({"index": i, "name": opts.get("name"), "success": False,
                                    "error": f"{type(exc).__name__}: {exc}"})
            return {
                "success": True,
                "mode": "batch",
                "numbering_scheme": numbering_scheme,
                "n_requested": n,
                "total": len(heavies),
                "successful": sum(1 for r in results if r.get("success")),
                "results": results,
            }

        # ---- SINGLE / BISPECIFIC ----
        bispecific = isinstance(heavy, (list, tuple))
        if bispecific and len(heavy) != 2:
            return {"success": False, "error": f"bispecific mode needs exactly 2 heavies, got {len(heavy)}"}
        sequences = _generate(list(heavy) if bispecific else heavy,
                              germline_seed, custom_seed, cdrs, filtering)

        return {
            "success": True,
            "mode": "bispecific" if bispecific else "single",
            "heavy_input": heavy,
            "numbering_scheme": numbering_scheme,
            "n_requested": n,
            "n_generated": len(sequences),
            "germline_seed": germline_seed,
            "filtering": filtering,
            "sequences": sequences
        }

    except ImportError:
        return {"success": False, "error": "LICHEN not installed. Install with: pip install git+https://github.com/oxpig/LICHEN.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def execute_lichen_score(pairs: list, cpu: bool = False, ncpu: int = -1) -> dict:
    """Score existing VH/VL pairings with LICHEN (light_log_likelihood + light_perplexity).

    pairs: list of {heavy, light, name?}.
    log_likelihood is a SUM over the light, so it is not comparable across lights
    of different length; perplexity divides by length first, so it is.
    """
    if not pairs:
        return {"success": False, "error": "Provide pairs=[{heavy, light}, ...]"}
    for i, p in enumerate(pairs):
        if not isinstance(p, dict) or not p.get("heavy") or not p.get("light"):
            return {"success": False, "error": f"pairs[{i}] needs both 'heavy' and 'light'"}

    try:
        import pandas as pd
        model, err = _load_lichen(cpu=cpu, ncpu=ncpu)
        if err:
            return err

        df = pd.DataFrame([{"heavy": p["heavy"], "light": p["light"]} for p in pairs])
        ll = model.light_log_likelihood(df.copy())["log_likelihood"].tolist()
        px = model.light_perplexity(df.copy())["perplexity"].tolist()

        results = [
            {"index": i, "name": p.get("name"),
             "log_likelihood": ll[i], "perplexity": px[i]}
            for i, p in enumerate(pairs)
        ]
        return {"success": True, "n_pairs": len(results), "results": results}

    except ImportError:
        return {"success": False, "error": "LICHEN not installed. Install with: pip install git+https://github.com/oxpig/LICHEN.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}
