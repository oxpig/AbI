# Tool failure handling

On any operator `status="error"` or inline tool failure, classify into one of these classes and apply the fixed first response. Do not re-derive the recovery strategy from scratch each time.

### Error taxonomy

| Class | Detect by (case-insensitive) | First response |
|---|---|---|
| `OOM` | `CUDA out of memory`, `CUBLAS_STATUS_ALLOC_FAILED`, `cuDNN error: CUDNN_STATUS_ALLOC_FAILED` | 1. `nvidia-smi` → identify orphan python PIDs not owned by this session. 2. `kill <PID>` for orphans. 3. `nvidia-smi` again to verify free VRAM. 4. Retry once. 5. If still fails: halve batch size (or split the batch across two serial operators) and retry. |
| `TIMEOUT` | operator exceeded its wall time; `.status` file not updated in > 5 min for a running operator | 1. Check `operator_<id>.status` for last progress line. 2. If progress was made: split the remaining input into smaller batches and resume. 3. If no progress: treat as `OOM` (often a silent GPU hang) — run the OOM recovery. |
| `MISSING_INPUT` | `FileNotFoundError`, `No such file or directory`, `Path ... does not exist` | 1. Check `state.json["key_files"]` for the expected artifact. 2. If the artifact was produced earlier in the run but the path drifted, rerun the producing step. 3. If it was never produced: a prior step was silently skipped — go back and run it. Do NOT fabricate inputs. |
| `BAD_SEQUENCE` | `invalid amino acid`, `ANARCI: sequence not recognized`, `Failed to number`, `unknown residue` | 1. Log the offending sequence ID in `state.json["errors"]`. 2. Validate with the pre-flight check (ANARCI numbering, standard AAs, no ambiguity codes). 3. Either fix the input (if obvious — e.g., strip trailing `*`) or exclude that sequence from the batch and continue. Never silently coerce. |
| `TOOL_BUG` | Python stack trace that doesn't match the classes above (e.g., `KeyError`, `AssertionError`, `IndexError` inside the tool itself) | 1. Save the full trace to `$RUN_DIR/errors/<tool>_<timestamp>.log`. 2. Do NOT retry blindly — the same inputs will fail the same way. 3. Tell the user: the tool itself is broken on this input. Ask whether to skip, patch, or abort. |
| `ENV` | `ImportError`, `ModuleNotFoundError`, `libcuda.so`, container mount errors | 1. Verify `$AbAI_PYTHON` is the interpreter from a successful `/abai-setup` — run `python3 abai_setup.py --check`. 2. Run `PYTHONPATH="$AbAI_HOME" "$AbAI_PYTHON" -c "import <module>"` to isolate. 3. Do not attempt to install packages — surface to the user. |
| `UNKNOWN` | none of the above match | Fall back to freeform diagnosis. Log under `TOOL_BUG` conventions. If the pattern repeats, promote it to a new class in this table. |

### Rules that apply to every class

1. **Classify before acting.** State the class name in your next message (e.g., *"OOM — killing orphan PIDs"*). Makes the recovery auditable and lets the user interrupt if you misclassified.
2. **Log every failure to `state.json["errors"]`** with `{class, tool, summary, artifact_path}` — before attempting recovery.
3. **Never silently skip a required step.** A failed tool does NOT mean the workflow proceeds without it. If recovery doesn't work, the step is still owed.
4. **Two-attempt cap.** If the fixed recovery doesn't resolve it in two tries, escalate to the user with the class, the log path, and what you tried.
5. **On repeated same-class failures within a run,** adjust strategy rather than repeating the recovery (e.g., if `OOM` keeps recurring even after killing orphans, the job itself is too large — reduce batch or switch to a lighter model).
