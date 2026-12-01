"""GPU verification for the uv environment.

The open question from Stage 2: TensorFlow 2.20 and torch 2.3.1+cu121 want
different nvidia-* CUDA wheels, and the lockfile pins that outcome without
proving it is correct. This runs both in one process, in the order
claude_agent imports them, and then runs real tools on top.
"""
import os
import sys
import traceback

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

results = []


def check(label, fn):
    try:
        detail = fn()
        results.append(("PASS", label, detail))
    except Exception as exc:
        results.append(("FAIL", label, f"{type(exc).__name__}: {exc}"))
        traceback.print_exc(file=sys.stderr)


def torch_cuda():
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("torch.cuda.is_available() is False")
    name = torch.cuda.get_device_name(0)
    a = torch.randn(512, 512, device="cuda")
    b = (a @ a).sum().item()
    return f"{torch.__version__} on {name}, matmul ok ({b:.1f})"


def torch_scatter_cuda():
    import torch
    from torch_scatter import scatter_add
    src = torch.randn(1000, device="cuda")
    idx = torch.randint(0, 10, (1000,), device="cuda")
    out = scatter_add(src, idx, dim=0)
    return f"torch_scatter on cuda ok, out shape {tuple(out.shape)}"


def torch_geometric_import():
    import torch_geometric
    return f"torch_geometric {torch_geometric.__version__} imports"


def antifold_import():
    """antifold pinned torch==2.3.1; it is overridden, so prove it still loads."""
    import antifold
    from antifold.esm.inverse_folding import gvp_modules  # uses torch_scatter
    return f"antifold imports under torch 2.7 (gvp_modules {bool(gvp_modules)})"


def tensorflow_gpu():
    import tensorflow as tf
    gpus = tf.config.list_physical_devices("GPU")
    if not gpus:
        raise RuntimeError("tf.config.list_physical_devices('GPU') is empty")
    for g in gpus:
        tf.config.experimental.set_memory_growth(g, True)
    with tf.device("/GPU:0"):
        x = tf.random.normal((512, 512))
        y = float(tf.reduce_sum(tf.matmul(x, x)))
    return f"{tf.__version__}, {len(gpus)} GPU(s), matmul ok ({y:.1f})"


HEAVY = ("QVQLVQSGAEVKKPGASVKVSCKASGYTFTSYAMHWVRQAPGQRLEWMGWINAGNGNTKYSQKFQ"
         "GRVTITRDTSASTAYMELSSLRSEDTAVYYCARDRGYTWFDYWGQGTLVTVSS")
LIGHT = ("DIQMTQSPSSLSASVGDRVTITCRASQSISSYLNWYQQKPGKAPKLLIYAASSLQSGVPSRFSGS"
         "GSGTDFTLTISSLQPEDFATYYCQQSYSTPPTFGQGTKVEIK")


def tool_humatch():
    """TensorFlow-backed tool, through the real code path."""
    from claude_agent import execute_humatch_classify
    r = execute_humatch_classify(heavy=HEAVY, light=LIGHT)
    if not r.get("success"):
        raise RuntimeError(r.get("error", "no error given"))
    return f"humatch_classify ok: {list(r)[:5]}"


def tool_ablang2():
    """torch-backed tool, in the same process as the TF one above."""
    from claude_agent import execute_ablang2_score
    r = execute_ablang2_score(heavy=HEAVY, light=LIGHT)
    if not r.get("success"):
        raise RuntimeError(r.get("error", "no error given"))
    return f"ablang2_score ok: {list(r)[:5]}"


def tool_structure():
    from claude_agent import execute_predict_structure
    r = execute_predict_structure(heavy=HEAVY, light=LIGHT)
    if not r.get("success"):
        raise RuntimeError(r.get("error", "no error given"))
    return f"predict_structure ok: {r.get('output_file') or list(r)[:5]}"


# Order matters: torch first, then TensorFlow, then tools that use both.
check("torch CUDA", torch_cuda)
check("torch_scatter CUDA", torch_scatter_cuda)
check("torch_geometric import", torch_geometric_import)
check("antifold import", antifold_import)
check("tensorflow GPU", tensorflow_gpu)
check("tool: humatch_classify (TF)", tool_humatch)
check("tool: ablang2_score (torch)", tool_ablang2)
check("tool: predict_structure (torch)", tool_structure)

print("\n" + "=" * 72)
print("GPU VERIFICATION RESULTS")
print("=" * 72)
for status, label, detail in results:
    print(f"{status}  {label}")
    print(f"      {detail}")
failed = [r for r in results if r[0] == "FAIL"]
print("=" * 72)
print(f"{len(results) - len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)
