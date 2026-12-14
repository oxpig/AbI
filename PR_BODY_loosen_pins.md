Declare direct dependencies with ranges; leave exact versions to uv.lock

`pyproject.toml` listed ~140 packages with `==`, most of them transitive (`asttokens`, `comm`, `pexpect`, `tzdata`, …), which reads like a `pip freeze`. `uv.lock` already pins every version and setup installs it with `--locked`, so those pins added no reproducibility. They only made upgrades and installs into other environments harder.

### What changes
- **`dependencies`:** the 30 packages AbI imports or runs. Each is a range with a floor at the tested version and a ceiling at the next major, e.g. `pandas>=2.2,<3`.
- **Two exact pins remain,** each with its reason in a comment:
  - `antifold==0.3.1`: its metadata is restated for this version only.
  - `ImmuneBuilder==1.2`: setup patches this release by string match.
- **Unchanged:** git dependencies stay at their commits. `torch`, `tensorflow` and `torch_scatter` in the extras stay exact, because their CUDA builds have to match.
- **`openbabel-wheel` is now declared explicitly:** ITsFlexible imports it on its prediction path (`base/utils.py`) without declaring it.
- **`override-dependencies` are ranges too:** wide enough for the stack, narrow enough to keep the contradicting upstream pins out.

### Effect on what gets installed
- **No version changes:** every package keeps the version it had in `uv.lock`.
- **35 packages drop out:** Jupyter, IPython and friends, pulled in by Humatch's notebooks. None is imported on a working path. Environments shrink from 4.3 to 3.6 GB on CPU and from 8.9 to 6.9 GB on GPU.
- **Upgrades:** `uv lock --upgrade` now resolves within the ranges. It is not applied here; run it as its own step, followed by `tests/regression_check.py`.

### Verified
- Fresh CPU and GPU environments built from this branch: **all 21 tools pass in both** (all except Hu-mAb, which needs an OPIG-internal asset). Humatch, AbLang2, ANARCI and TAP give identical results in the two.
- GPU environment: torch 2.7.1+cu126 (CUDA 12.6, cuDNN 9.5.1) and TensorFlow 2.20 (built for CUDA 12.5, cuDNN 9) share one set of nvidia wheels. Every one of TensorFlow's `and-cuda` requirements is satisfied, and 30/30 CUDA libraries load. Only `tensorflow` is installed on GPU and only `tensorflow-cpu` on CPU.
- `uv pip check`: the only conflicts are the documented overrides (ITsFlexible's old pins, wandb's protobuf cap, biopandas' looseversion) plus Humatch's restated metadata.
- Upgrading a 0.8.30 install removes 32 packages with no damage, and the regression passes 7/7.

**Not tested:** a run on a real GPU, since no GPU node was available. To check on one:
```
python3 abi_setup.py --extra gpu && .venv/bin/python tests/gpu_check.py
```

Bump to 0.8.32.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
