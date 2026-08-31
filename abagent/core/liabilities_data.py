"""Liability motif and safe-substitution reference tables.

Shared by the `liabilities` agent (scan + suggest fixes). Kept separate from
that agent's tool.py so the literature-backed data tables are easy to find
and cite independently of the scanning logic.
"""

# Liability definitions: (name, region, regex, description)
# Region codes: "fv" = scan all Fv positions; "cdrs_verniers" = match must touch a CDR or vernier; "nterminus" = position 1 only.
LIABILITIES = [
    ("N-linked glycosylation", "fv", r"N[^P][ST]", "Heterogeneous glycoforms"),
    ("Met oxidation", "cdrs_verniers", r"M", "Loss of binding"),
    ("Trp oxidation", "cdrs_verniers", r"W", "Aggregation risk"),
    ("Asn deamidation", "cdrs_verniers", r"N[GST]", "Charge variants"),
    ("Asp isomerization", "cdrs_verniers", r"D[GSTDH]", "Structure changes"),
    ("Lysine glycation", "cdrs_verniers", r"(?:KE|KD|EK|ED)", "Heterogeneity"),
    ("N-terminal glutamate", "nterminus", r"E", "N-terminal heterogeneity (pyroglutamate cyclization); CMC-managed, often acceptable"),
    ("Integrin binding", "fv", r"(?:RGD|RYD|LDV)", "Off-target binding"),
    ("CD11c/CD18 binding", "fv", r"GPR", "Off-target binding"),
    ("Fragmentation", "cdrs_verniers", r"DP", "Cleavage risk"),
]

# Safe substitution lookup: motif -> [(description, position_in_motif, new_aa)]
# Each list contains alternative fixes to be evaluated as EQUAL candidates — list order is NOT a preference ranking.
# Standard substitutions from the developability literature: Wakankar & Borchardt 2006 J Pharm Sci 95 (Asp isomerization);
# Robinson & Robinson 2001 PNAS (deamidation); Liu et al. 2008 J Pharm Sci 97 (Met oxidation); Wei et al. 2007 Anal Chem 79
# (Trp oxidation); Vlasak & Ionescu 2011 mAbs 3 (DP fragmentation); Ruoslahti 1996 Annu Rev Cell Dev Biol 12 (RGD/LDV).
SAFE_FIXES = {
    "NG": [("N->Q: removes deamidation motif (isosteric)", 0, "Q"), ("G->A: blocks deamidation", 1, "A")],
    "NS": [("N->Q: removes deamidation motif", 0, "Q"), ("S->A: blocks deamidation", 1, "A")],
    "NT": [("N->Q: removes deamidation motif", 0, "Q"), ("T->A: blocks deamidation", 1, "A")],
    "DG": [("D->E: retains charge, blocks isomerization", 0, "E"), ("G->A: blocks isomerization", 1, "A")],
    "DS": [("D->E: retains charge", 0, "E"), ("S->A: blocks isomerization", 1, "A")],
    "DT": [("D->E: retains charge", 0, "E"), ("T->A: blocks isomerization", 1, "A")],
    "DD": [("first D->E: retains charge", 0, "E")],
    "DH": [("D->E: retains charge", 0, "E"), ("H->N: blocks isomerization", 1, "N")],
    "DP": [("D->E: removes cleavage site", 0, "E")],
    "M": [("M->L: hydrophobic substitution", 0, "L"), ("M->I: hydrophobic substitution", 0, "I")],
    "W": [("W->Y: aromatic substitution", 0, "Y"), ("W->F: aromatic substitution", 0, "F")],
    "RGD": [("G->A: breaks integrin-binding motif", 1, "A")],
    "RYD": [("Y->F: breaks integrin-binding motif", 1, "F")],
    "LDV": [("D->E: breaks integrin-binding motif", 1, "E")],
    "GPR": [("P->A: breaks CD11c/CD18 motif", 1, "A")],
}
