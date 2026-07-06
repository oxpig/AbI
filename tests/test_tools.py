"""Tests for claude_agent.py tool functions.

Covers:
1. Import/smoke tests for all execute_* functions
2. Bug fix verification (check_liabilities false positives)
3. Refactor consistency (check_liabilities vs suggest_liability_fixes)
4. Regression tests on known sequences (4D5, trastuzumab)
5. End-to-end optimization workflow
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import traceback

# Test sequences
MURINE_4D5_VH = "EVQLQQSGPELVKPGASVKISCKASGYTFTDYTIHWVKQRPGQGLEWIGRIYPTNGYTRYDPKFKDKATLTVDKSSSTVYMELSSLTSEDTAVYYCSRWGGDGFYAMDYWGQGTTLTVSS"
MURINE_4D5_VL = "DIQMTQSPSSLSASVGDRVTITCRASQDVNTAVAWYQQKPGKAPKLLIYSASFLESGVPSRFSGSRSGTDFTLTISSLQPEDFATYYCQQHYTTPPTFGQGTKVEIK"
TRASTUZUMAB_VH = "EVQLVESGGGLVQPGGSLRLSCAASGFNIKDTYIHWVRQAPGKGLEWVARIYPTNGYTRYADSVKGRFTISADTSKNTAYLQMNSLRAEDTAVYYCSRWGGDGFYAMDYWGQGTLVTVSS"
TRASTUZUMAB_VL = "DIQMTQSPSSLSASVGDRVTITCRASQDVNTAVAWYQQKPGKAPKLLIYSASFLYSGVPSRFSGSRSGTDFTLTISSLQPEDFATYYCQQHYTTPPTFGQGTKVEIK"

passed = 0
failed = 0
errors = []


def run_test(name, func):
    global passed, failed, errors
    try:
        func()
        passed += 1
        print(f"  PASS  {name}")
    except AssertionError as e:
        failed += 1
        errors.append((name, str(e)))
        print(f"  FAIL  {name}: {e}")
    except Exception as e:
        failed += 1
        errors.append((name, f"{type(e).__name__}: {e}"))
        print(f"  ERROR {name}: {type(e).__name__}: {e}")
        traceback.print_exc()


# =========================================================================
# 1. IMPORT & SMOKE TESTS
# =========================================================================

print("\n=== 1. Import & Smoke Tests ===")

def test_imports():
    from claude_agent import (
        execute_anarci_number,
        execute_check_liabilities,
        execute_suggest_liability_fixes,
        execute_mutate_sequence,
        execute_humatch_classify,
        execute_humatch_humanise,
        execute_run_tap,
        execute_run_antifold,
        execute_predict_structure,
        execute_python,
        execute_memory_store,
        execute_memory_recall,
        execute_memory_list,
        execute_memory_compare,
        execute_think,
    )
    # Also check shared helpers and constants are accessible
    from claude_agent import (
        IMGT_CDR1, IMGT_CDR2, IMGT_CDR3, ALL_CDRS,
        IMGT_VERNIERS, CDRS_VERNIERS,
        LIABILITIES, SAFE_FIXES, CHAIN_TYPE_NAMES,
        _run_anarci_and_parse, _get_region,
        TAP_SINGULARITY_IMAGE, MEMORY_FILE,
    )
    assert len(IMGT_CDR1) == 12, f"IMGT_CDR1 should have 12 positions, got {len(IMGT_CDR1)}"
    assert len(LIABILITIES) == 10, f"LIABILITIES should have 10 entries, got {len(LIABILITIES)}"
    assert len(SAFE_FIXES) > 0

run_test("all imports successful", test_imports)


def test_shared_helper():
    from claude_agent import _run_anarci_and_parse
    result = _run_anarci_and_parse(MURINE_4D5_VH, assign_germline=True)
    assert result["success"], f"Failed: {result.get('error')}"
    assert result["chain_type"] == "H"
    assert result["species"] == "mouse"
    assert len(result["numbered_int"]) > 100
    assert len(result["fv_seq"]) > 100
    assert len(result["fv_seq"]) == len(result["fv_positions"])
    assert result["numbered_str"] is not None
    assert result["numbering_entries"] is not None

run_test("shared ANARCI helper works", test_shared_helper)


def test_get_region():
    from claude_agent import _get_region
    assert _get_region(1) == "Framework"
    assert _get_region(27) == "CDR1"
    assert _get_region(38) == "CDR1"
    assert _get_region(56) == "CDR2"
    assert _get_region(65) == "CDR2"
    assert _get_region(105) == "CDR3"
    assert _get_region(117) == "CDR3"
    assert _get_region(80) == "Framework"

run_test("_get_region position mapping", test_get_region)


# =========================================================================
# 2. BUG FIX VERIFICATION: check_liabilities false positives
# =========================================================================

print("\n=== 2. Bug Fix Verification ===")

def test_no_false_positive_across_boundaries():
    """The old code joined non-adjacent CDR/vernier residues, creating fake motifs.
    This test verifies that non-adjacent N and G don't create a false NG deamidation hit."""
    from claude_agent import _run_anarci_and_parse, CDRS_VERNIERS

    # Parse the 4D5 heavy chain
    parsed = _run_anarci_and_parse(MURINE_4D5_VH)
    assert parsed["success"]

    fv_seq = parsed["fv_seq"]
    fv_positions = parsed["fv_positions"]

    # Find all positions where N is followed by G in the fv_seq
    import re
    for match in re.finditer(r"N[GST]", fv_seq):
        start = match.start()
        pos1 = fv_positions[start]
        pos2 = fv_positions[start + 1]
        # The two positions must be adjacent in IMGT numbering (differ by 1)
        # or at most differ by a small gap (insertion codes)
        assert abs(pos2 - pos1) <= 1, (
            f"False positive: N at IMGT {pos1} and {fv_seq[start+1]} at IMGT {pos2} "
            f"are not adjacent (gap={pos2-pos1})"
        )

run_test("no false positives across position boundaries", test_no_false_positive_across_boundaries)


def test_check_liabilities_returns_positions():
    """Verify the fixed check_liabilities returns IMGT positions for each match."""
    from claude_agent import execute_check_liabilities

    result = execute_check_liabilities(MURINE_4D5_VH, "Heavy")
    assert result["success"]

    for liability in result["liabilities"]:
        assert "motifs_found" in liability
        for motif_info in liability["motifs_found"]:
            assert isinstance(motif_info, dict), (
                f"motifs_found should contain dicts, got {type(motif_info)}: {motif_info}"
            )
            assert "motif" in motif_info, f"Missing 'motif' key in {motif_info}"
            assert "imgt_positions" in motif_info, f"Missing 'imgt_positions' key in {motif_info}"
            assert isinstance(motif_info["imgt_positions"], list)
            assert len(motif_info["imgt_positions"]) > 0

run_test("check_liabilities returns IMGT positions", test_check_liabilities_returns_positions)


# =========================================================================
# 3. REFACTOR CONSISTENCY: check_liabilities vs suggest_liability_fixes
# =========================================================================

print("\n=== 3. Refactor Consistency ===")

def _compare_liability_counts(sequence, chain_name):
    """Helper: verify check_liabilities and suggest_liability_fixes report same counts."""
    from claude_agent import execute_check_liabilities, execute_suggest_liability_fixes

    cl = execute_check_liabilities(sequence, chain_name)
    slf = execute_suggest_liability_fixes(sequence, chain_name)

    assert cl["success"], f"check_liabilities failed: {cl.get('error')}"
    assert slf["success"], f"suggest_liability_fixes failed: {slf.get('error')}"

    # Build per-type counts
    cl_by_type = {}
    for l in cl["liabilities"]:
        cl_by_type[l["liability"]] = cl_by_type.get(l["liability"], 0) + l["count"]

    slf_by_type = {}
    for s in slf["suggestions"]:
        name = s["liability"]
        slf_by_type[name] = slf_by_type.get(name, 0) + 1

    # Compare totals
    assert cl["total_liabilities"] == slf["total_liabilities"], (
        f"{chain_name}: total mismatch: check={cl['total_liabilities']}, suggest={slf['total_liabilities']}"
    )

    # Compare per-type
    all_types = sorted(set(list(cl_by_type.keys()) + list(slf_by_type.keys())))
    for t in all_types:
        c = cl_by_type.get(t, 0)
        s = slf_by_type.get(t, 0)
        assert c == s, f"{chain_name}: {t} mismatch: check={c}, suggest={s}"


def test_consistency_4d5_heavy():
    _compare_liability_counts(MURINE_4D5_VH, "4D5_Heavy")

def test_consistency_4d5_light():
    _compare_liability_counts(MURINE_4D5_VL, "4D5_Light")

def test_consistency_trastuzumab_heavy():
    _compare_liability_counts(TRASTUZUMAB_VH, "Trastuzumab_Heavy")

def test_consistency_trastuzumab_light():
    _compare_liability_counts(TRASTUZUMAB_VL, "Trastuzumab_Light")

run_test("consistency: 4D5 heavy chain", test_consistency_4d5_heavy)
run_test("consistency: 4D5 light chain", test_consistency_4d5_light)
run_test("consistency: trastuzumab heavy chain", test_consistency_trastuzumab_heavy)
run_test("consistency: trastuzumab light chain", test_consistency_trastuzumab_light)


# =========================================================================
# 4. REGRESSION TESTS ON KNOWN SEQUENCES
# =========================================================================

print("\n=== 4. Regression Tests ===")

def test_anarci_4d5_heavy():
    from claude_agent import execute_anarci_number
    r = execute_anarci_number(MURINE_4D5_VH, "Heavy")
    assert r["success"]
    assert r["is_antibody"] == True
    assert r["is_tcr"] == False
    assert r["chain_type"] == "H"
    assert r["species"] == "mouse"
    assert r["cdrs"]["CDR3"] == "SRWGGDGFYAMDY"
    assert r["cdrs"]["CDR1"] is not None
    assert r["cdrs"]["CDR2"] is not None
    assert r["numbered_positions"] > 100

run_test("anarci: 4D5 heavy chain identification", test_anarci_4d5_heavy)


def test_anarci_4d5_light():
    from claude_agent import execute_anarci_number
    r = execute_anarci_number(MURINE_4D5_VL, "Light")
    assert r["success"]
    assert r["is_antibody"] == True
    assert r["chain_type"] in ("K", "L"), f"Expected K or L, got {r['chain_type']}"

run_test("anarci: 4D5 light chain identification", test_anarci_4d5_light)


def test_anarci_trastuzumab_human():
    from claude_agent import execute_anarci_number
    r = execute_anarci_number(TRASTUZUMAB_VH, "Heavy")
    assert r["success"]
    assert r["chain_type"] == "H"
    assert r["species"] == "human"
    # Trastuzumab has the same CDR-H3 as 4D5
    assert r["cdrs"]["CDR3"] == "SRWGGDGFYAMDY"

run_test("anarci: trastuzumab is human heavy chain", test_anarci_trastuzumab_human)


def test_anarci_non_antibody():
    from claude_agent import execute_anarci_number
    r = execute_anarci_number("MVLSPADKTNVKAAWGKVGAHAGEYGAEALERMFLSFPTTKTYFPHFDLSH", "Test")
    # Hemoglobin sequence — should not be an antibody
    assert r["success"]
    assert r["is_antibody"] == False

run_test("anarci: non-antibody sequence rejected", test_anarci_non_antibody)


def test_check_liabilities_4d5_heavy_counts():
    from claude_agent import execute_check_liabilities
    r = execute_check_liabilities(MURINE_4D5_VH, "Heavy")
    assert r["success"]
    # Known liabilities for 4D5 heavy chain (verified manually):
    # Met oxidation: 1 (M at 115)
    # Trp oxidation: 4 (W at 41, 52, 107, 118)
    # Asn deamidation: 1 (NG at 62-63)
    # Asp isomerization: 1 (DG at 110-111)
    # N-terminal Glu: 1 (E at 1)
    # Integrin binding: 1 (RYD at 66-68)
    assert r["total_liabilities"] == 9, f"Expected 9 liabilities, got {r['total_liabilities']}"

    # Check specific liability types are present
    liability_names = {l["liability"] for l in r["liabilities"]}
    assert "Met oxidation" in liability_names
    assert "Trp oxidation" in liability_names
    assert "Asn deamidation" in liability_names
    assert "N-terminal Glu" in liability_names

run_test("check_liabilities: 4D5 heavy counts match expected", test_check_liabilities_4d5_heavy_counts)


def test_suggest_fixes_has_mutations():
    from claude_agent import execute_suggest_liability_fixes
    r = execute_suggest_liability_fixes(MURINE_4D5_VH, "Heavy")
    assert r["success"]
    assert r["total_liabilities"] > 0

    # Each suggestion should have suggested_fixes with mutation strings
    for s in r["suggestions"]:
        assert "suggested_fixes" in s
        assert len(s["suggested_fixes"]) > 0
        for fix in s["suggested_fixes"]:
            assert "mutation" in fix
            assert "risk" in fix

run_test("suggest_liability_fixes: returns actionable mutations", test_suggest_fixes_has_mutations)


def test_mutate_sequence_basic():
    from claude_agent import execute_mutate_sequence
    # Mutate E1Q (N-terminal Glu fix)
    r = execute_mutate_sequence(MURINE_4D5_VH, "E1Q", "Heavy")
    assert r["success"]
    assert r["total_applied"] == 1
    assert r["total_failed"] == 0
    assert r["sequence_changed"] == True
    assert r["mutated_sequence"][0] == "Q"  # First AA changed from E to Q
    assert r["mutated_sequence"][1:] == MURINE_4D5_VH[1:]  # Rest unchanged

run_test("mutate_sequence: E1Q mutation applied correctly", test_mutate_sequence_basic)


def test_mutate_sequence_wrong_original():
    from claude_agent import execute_mutate_sequence
    # Try to mutate A1Q but position 1 is actually E
    r = execute_mutate_sequence(MURINE_4D5_VH, "A1Q", "Heavy")
    assert r["success"]
    assert r["total_applied"] == 0
    assert r["total_failed"] == 1
    assert r["sequence_changed"] == False

run_test("mutate_sequence: wrong original AA correctly rejected", test_mutate_sequence_wrong_original)


def test_mutate_sequence_multiple():
    from claude_agent import execute_mutate_sequence
    # Apply two mutations
    r = execute_mutate_sequence(MURINE_4D5_VH, "E1Q, V2L", "Heavy")
    assert r["success"]
    assert r["total_applied"] == 2
    assert r["mutated_sequence"][0] == "Q"

run_test("mutate_sequence: multiple mutations", test_mutate_sequence_multiple)


def test_python_execute():
    from claude_agent import execute_python
    r = execute_python("result = 2 + 2\nprint(result)")
    assert r["success"]
    assert "4" in r["stdout"]

run_test("python_execute: basic execution", test_python_execute)


def test_memory_roundtrip():
    from claude_agent import execute_memory_store, execute_memory_recall, execute_memory_list

    # Store
    r1 = execute_memory_store("test_ab", heavy="AAA", light="BBB", scores={"cnn_p": 0.95})
    assert r1["success"]

    # Recall
    r2 = execute_memory_recall("test_ab")
    assert r2["success"]
    assert r2["antibody"]["heavy"] == "AAA"
    assert r2["antibody"]["scores"]["cnn_p"] == 0.95

    # List
    r3 = execute_memory_list()
    assert r3["success"]
    names = [a["name"] for a in r3["antibodies"]]
    assert "test_ab" in names

    # Cleanup
    import os
    if os.path.exists("antibody_memory.json"):
        os.remove("antibody_memory.json")

run_test("memory: store/recall/list roundtrip", test_memory_roundtrip)


def test_think_tool():
    from claude_agent import execute_think
    r = execute_think(decision="Test decision", what_i_learned="Something")
    assert r["success"]
    assert r["thought"]["decision"] == "Test decision"

run_test("think tool returns structured thought", test_think_tool)


# =========================================================================
# 5. END-TO-END OPTIMIZATION WORKFLOW
# =========================================================================

print("\n=== 5. End-to-End Workflow ===")

def test_e2e_workflow():
    """Simulate a mini optimization: validate -> check liabilities -> suggest fix -> mutate -> re-check."""
    from claude_agent import (
        execute_anarci_number,
        execute_check_liabilities,
        execute_suggest_liability_fixes,
        execute_mutate_sequence,
    )

    # Step 1: Validate
    r_anarci = execute_anarci_number(MURINE_4D5_VH, "Heavy")
    assert r_anarci["success"]
    assert r_anarci["is_antibody"]

    # Step 2: Check liabilities
    r_liab = execute_check_liabilities(MURINE_4D5_VH, "Heavy")
    assert r_liab["success"]
    original_count = r_liab["total_liabilities"]
    assert original_count > 0, "Expected some liabilities in murine 4D5"

    # Step 3: Get fix suggestions
    r_fixes = execute_suggest_liability_fixes(MURINE_4D5_VH, "Heavy")
    assert r_fixes["success"]

    # Find the N-terminal Glu fix (safest, framework region)
    e1q_fix = None
    for s in r_fixes["suggestions"]:
        if s["liability"] == "N-terminal Glu":
            for fix in s["suggested_fixes"]:
                if fix["mutation"] == "E1Q":
                    e1q_fix = fix
                    break
    assert e1q_fix is not None, "Expected E1Q fix suggestion for N-terminal Glu"

    # Step 4: Apply mutation
    r_mutate = execute_mutate_sequence(MURINE_4D5_VH, "E1Q", "Heavy")
    assert r_mutate["success"]
    assert r_mutate["total_applied"] == 1
    mutated = r_mutate["mutated_sequence"]

    # Step 5: Re-check liabilities
    r_recheck = execute_check_liabilities(mutated, "Heavy")
    assert r_recheck["success"]

    # N-terminal Glu should be gone
    liability_names = {l["liability"] for l in r_recheck["liabilities"]}
    assert "N-terminal Glu" not in liability_names, "N-terminal Glu should be fixed after E1Q"

    # Total should be one less
    assert r_recheck["total_liabilities"] == original_count - 1, (
        f"Expected {original_count - 1} liabilities after fix, got {r_recheck['total_liabilities']}"
    )

run_test("end-to-end: validate -> liabilities -> fix -> verify", test_e2e_workflow)


# =========================================================================
# 6. NEW TOOLS — AbLang, AbLang2, LICHEN, p-IgGen, SPACE2, Paragraph, SCALOP, KA-Search
# =========================================================================

print("\n=== 6. New Tools ===")


def test_new_tool_imports():
    from claude_agent import (
        execute_ablang_restore,
        execute_ablang2_score,
        execute_run_lichen,
        execute_run_piggen,
        execute_run_space2,
        execute_run_paragraph,
        execute_run_scalop,
        execute_run_kasearch,
    )

run_test("new tools: all 8 import successfully", test_new_tool_imports)


def test_ablang_restore():
    from claude_agent import execute_ablang_restore
    # Mask first position of trastuzumab VH
    r = execute_ablang_restore(
        '*' + TRASTUZUMAB_VH[1:], "heavy"
    )
    assert r["success"], f"Failed: {r.get('error')}"
    assert r["positions_restored"] == 1
    assert r["restored_sequence"][0] == 'E', f"Expected E, got {r['restored_sequence'][0]}"

run_test("ablang_restore: fills masked position", test_ablang_restore)


def test_ablang_restore_with_mask_positions():
    from claude_agent import execute_ablang_restore
    r = execute_ablang_restore(TRASTUZUMAB_VH, "heavy", mask_positions=[1])
    assert r["success"], f"Failed: {r.get('error')}"
    assert r["positions_restored"] == 1
    assert len(r["restored_sequence"]) == len(TRASTUZUMAB_VH)

run_test("ablang_restore: mask_positions parameter", test_ablang_restore_with_mask_positions)


def test_ablang2_score():
    from claude_agent import execute_ablang2_score
    r = execute_ablang2_score(TRASTUZUMAB_VH, MURINE_4D5_VL)
    assert r["success"], f"Failed: {r.get('error')}"
    assert len(r["restored_heavy"]) > 0
    assert len(r["restored_light"]) > 0
    assert r["sequence_length"] > 0

run_test("ablang2_score: paired scoring", test_ablang2_score)


def test_scalop():
    from claude_agent import execute_run_scalop
    r = execute_run_scalop(TRASTUZUMAB_VH)
    assert r["success"], f"Failed: {r.get('error')}"
    assert "H1" in r["canonical_forms"], f"Expected H1 canonical form, got: {r['canonical_forms']}"
    assert len(r["assignments"]) >= 2  # At least H1 and H2

run_test("scalop: canonical form assignment", test_scalop)


def test_scalop_light_chain():
    from claude_agent import execute_run_scalop
    r = execute_run_scalop(MURINE_4D5_VL)
    assert r["success"], f"Failed: {r.get('error')}"
    # Light chain should have L1, L2, L3 canonical forms
    assert any(k.startswith("L") for k in r["canonical_forms"]), f"Expected L* forms, got: {r['canonical_forms']}"

run_test("scalop: light chain canonical forms", test_scalop_light_chain)


def test_lichen():
    from claude_agent import execute_run_lichen
    r = execute_run_lichen(TRASTUZUMAB_VH, n=2)
    assert r["success"], f"Failed: {r.get('error')}"
    assert r["n_generated"] >= 1, f"Expected ≥1 sequences, got {r['n_generated']}"
    assert isinstance(r["sequences"], list)
    # Each sequence should be a string (light chain)
    for seq in r["sequences"]:
        assert isinstance(seq, str), f"Expected string sequence, got {type(seq)}"
        assert len(seq) > 50, f"Light chain too short: {len(seq)}"

run_test("lichen: light chain generation", test_lichen)


def test_kasearch():
    from claude_agent import execute_run_kasearch
    r = execute_run_kasearch([TRASTUZUMAB_VH], chain="Heavy", species="Any")
    assert r["success"], f"Failed: {r.get('error')}"
    assert r["n_queries"] == 1

run_test("kasearch: sequence search", test_kasearch)


# =========================================================================
# SUMMARY
# =========================================================================

print("\n" + "=" * 50)
total = passed + failed
print(f"RESULTS: {passed}/{total} passed, {failed} failed")
if errors:
    print("\nFailed tests:")
    for name, err in errors:
        print(f"  - {name}: {err}")
print("=" * 50)

sys.exit(0 if failed == 0 else 1)
