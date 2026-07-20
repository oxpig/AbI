# config.py template for the ab-diversity-select pipeline.
# Copy into the run dir alongside pipeline.py and edit.

CSV="/abs/path/to/results_case_N.csv"   # results CSV (one antibody per row)
REF_NAME="optimized_seed"               # the reference row's `name`
EXTRA_EXCLUDE=[]                        # other non-candidate rows to skip, e.g. ["Parental"]
CASE="case_N"                           # short label
TITLE="CASE N"                          # report title

GATE="hard"                             # "hard" (seed reference) or "soft" (murine parental)
N_SELECT=10                             # how many to select when SPLIT is None

SPLIT=None                              # or: {"close_kw":"close","diverse_kw":"diverse",
                                        #      "n_close":5,"n_diverse":9}

# Optional: substitutions exempted from the gate (engineered levers).
# Default if omitted: [("H",84,"K","E")]  (VH-84 K->E PPC-fix lever)
# EXEMPT_SUBS=[("H",84,"K","E"), ("H",84,"K","Q")]
