"""Time the model tools, so "works on GPU" can be separated from "is faster".

Run the same script on a GPU node and on a CPU-only one and compare. It
reports where the work actually happened, not where it was supposed to, so a
tool that quietly fell back to the CPU shows up as such rather than as a
disappointing speed-up.

    python tests/timing_check.py [--repeat 1]

Each tool is timed twice by default: the first call pays for weight loading
and CUDA context setup, which is real cost a user pays once per process but
not per sequence, so both numbers are reported rather than averaged.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

HEAVY = ("QVQLVQSGAEVKKPGASVKVSCKASGYTFTSYAMHWVRQAPGQRLEWMGWINAGNGNTKYSQKFQ"
         "GRVTITRDTSASTAYMELSSLRSEDTAVYYCARDRGYTWFDYWGQGTLVTVSS")
LIGHT = ("DIQMTQSPSSLSASVGDRVTITCRASQSISSYLNWYQQKPGKAPKLLIYAASSLQSGVPSRFSGS"
         "GSGTDFTLTISSLQPEDFATYYCQQSYSTPPTFGQGTKVEIK")


def device_report():
    out = {}
    try:
        import torch
        out["torch"] = torch.__version__
        out["torch_cuda"] = bool(torch.cuda.is_available())
        out["gpu"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
    except Exception as exc:
        out["torch_error"] = str(exc)
    try:
        import tensorflow as tf
        out["tf_gpus"] = len(tf.config.list_physical_devices("GPU"))
    except Exception as exc:
        out["tf_error"] = str(exc)
    return out


def timed(label, fn, repeat):
    runs = []
    detail = ""
    for i in range(repeat):
        start = time.perf_counter()
        try:
            detail = fn()
            ok = True
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"
            ok = False
        runs.append(round(time.perf_counter() - start, 2))
        if not ok:
            break
    return {"tool": label, "seconds": runs, "detail": str(detail)[:120]}


def ok(r):
    if not r.get("success"):
        raise RuntimeError(str(r.get("error"))[:150])
    return "ok"


def structure():
    from claude_agent import execute_predict_structure
    return ok(execute_predict_structure(heavy=HEAVY, light=LIGHT))


def ablang2():
    from claude_agent import execute_ablang2_score
    return ok(execute_ablang2_score(heavy=HEAVY, light=LIGHT))


def humatch():
    from claude_agent import execute_humatch_classify
    return ok(execute_humatch_classify(heavy=HEAVY, light=LIGHT))


def tap():
    from claude_agent import execute_run_tap
    return ok(execute_run_tap(heavy=HEAVY, light=LIGHT))


def lichen():
    from claude_agent import execute_run_lichen
    return ok(execute_run_lichen(heavy=HEAVY, n=2))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", type=int, default=2,
                    help="calls per tool; the first pays start-up cost")
    args = ap.parse_args(argv)

    env = device_report()
    results = [timed(name, fn, args.repeat) for name, fn in (
        ("predict_structure", structure),
        ("ablang2_score", ablang2),
        ("humatch_classify", humatch),
        ("run_tap", tap),
        ("run_lichen", lichen),
    )]
    print("TIMING" + json.dumps({"env": env, "results": results}))

    where = "GPU" if env.get("torch_cuda") else "CPU"
    print(f"\n{'=' * 60}\nTIMINGS on {where}"
          f"  (torch cuda={env.get('torch_cuda')}, tf gpus={env.get('tf_gpus')})")
    if env.get("gpu"):
        print(f"  {env['gpu']}")
    print("=" * 60)
    for r in results:
        runs = " / ".join(f"{s:.1f}s" for s in r["seconds"])
        print(f"  {r['tool']:<20} {runs:<18} {r['detail']}")
    print("  (first call includes weight loading and CUDA setup)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
