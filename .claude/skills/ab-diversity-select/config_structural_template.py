# config for structural_pipeline.py.  Copy into the run dir AS config.py, edit, then:
#   AbAI_HOME="${AbAI_HOME:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
#   PYTHONPATH="$AbAI_HOME" "${AbAI_PYTHON:-$AbAI_HOME/venv/bin/python}" \
#       "$AbAI_HOME/.claude/skills/ab-diversity-select/structural_pipeline.py"

CSV         = "results_case_N.csv"          # one antibody per row; needs name, VH, VL, CNN_*, ABB_confidence, mutations_from_original
REF_NAME    = "Original_parental"           # the row everything is compared to
EXTRA_EXCLUDE = []                          # non-candidate rows to skip, e.g. ["Parental"] (a murine humanness ref)
STRUCT_DIR  = "final_structures"            # dir with one IMGT-numbered PDB per candidate, named "<name>.pdb" (chains H/L)
PARENTAL_PDB= "parental_struct.pdb"         # reference IMGT-numbered PDB (chains H/L)

N_SELECT    = 10                            # single-pool selection count (used when SPLIT is None)
CLUSTER_MODE = "threshold"                  # "threshold" (default) or "fixed_k".
                                            #   "threshold": cluster COUNT emerges from the data, then N picked
                                            #     from families by quality (lone outliers must earn their slot).
                                            #   "fixed_k": OLD behaviour -> force EXACTLY N_SELECT clusters (Ward),
                                            #     take one representative each -> exactly N_SELECT outputs.
                                            #     (CLUSTER_THRESHOLD is ignored in fixed_k mode.)
CLUSTER_THRESHOLD = None                    # threshold mode only. int: cluster = candidates within this many VH+VL
                                            #   subs of each other. None -> data-relative auto (~0.3x median pairwise).
                                            #   Run once, read the "threshold t -> k families" line, tune if needed.
SPLIT       = None                          # or {"close_kw":"close","diverse_kw":"diverse","n_close":5,"n_diverse":9}
GATE        = "soft"                        # "soft" keep all | "hard" drop candidates with >=1 interface risky-critical
CUT         = 4.5                           # side-chain heavy-atom contact cutoff (A) for interface / CDR

# Path written into the .pml BASE line = where YOU open the structures locally
# (must contain PARENTAL_PDB and the per-candidate PDBs). Forward slashes on Windows.
PYMOL_BASE  = "C:/Users/you/path/to/structures"
TITLE       = "CASE N"
