"""
OPIG Antibody Tools — MCP server.

Exposes the OPIG antibody-engineering tools as MCP tools so any MCP-capable
LLM agent can call them. Each tool is a thin wrapper that POSTs to an OPIG web
service (configured in endpoints.py) — NO local env, GPU, or model weights are
required to run this server. It is client-agnostic (works with Claude or any
other MCP client).

Run it:
    # local / dev (stdio transport — for an MCP client on the same machine)
    pip install -r requirements.txt
    OPIG_BASE_URL=https://your.opig.api python server.py

    # hosted (HTTP transport — for a remote agent / your webserver's agent)
    MCP_TRANSPORT=streamable-http OPIG_BASE_URL=https://your.opig.api python server.py

Tool signatures mirror the documented OPIG tools (see abagent_reference.md).
The actual HTTP wiring lives in endpoints.py — edit that, not this file.
"""

from typing import Optional

from mcp.server.fastmcp import FastMCP

from endpoints import call_opig

mcp = FastMCP("opig-antibody-tools")


# ---------------------------------------------------------------------------
# Validation / annotation (CPU-only on the OPIG side)
# ---------------------------------------------------------------------------

@mcp.tool()
async def anarci_number(sequence: str, chain_name: str = "Chain") -> dict:
    """Number an antibody variable-domain sequence with ANARCI (IMGT scheme).
    Returns: is_antibody, chain_type (H/K/L/A/B), species, cdrs, germlines,
    sequence_quality. Use this first to validate any sequence."""
    return await call_opig("anarci_number", {"sequence": sequence, "chain_name": chain_name})


@mcp.tool()
async def run_scalop(sequence: str) -> dict:
    """Assign canonical forms to CDR loops (SCALOP). Accepts VH, VL, or
    'VH/VL' joined by '/'. Same canonical form before/after a mutation means
    the loop structure is likely preserved."""
    return await call_opig("run_scalop", {"sequence": sequence})


@mcp.tool()
async def check_liabilities(sequence: str, chain_name: str = "Chain") -> dict:
    """Scan a sequence for sequence-liability motifs (glycosylation,
    deamidation, isomerization, oxidation, etc.). Returns total_liabilities and
    a per-liability breakdown with IMGT positions and risk."""
    return await call_opig("check_liabilities", {"sequence": sequence, "chain_name": chain_name})


@mcp.tool()
async def suggest_liability_fixes(sequence: str, chain_name: str = "Chain") -> dict:
    """Suggest rule-based fixes for each detected liability motif. Returns
    candidate mutations per motif with their region and risk."""
    return await call_opig("suggest_liability_fixes", {"sequence": sequence, "chain_name": chain_name})


@mcp.tool()
async def mutate_sequence(sequence: str, mutations: str, chain_name: str = "Chain") -> dict:
    """Apply point mutations to a sequence. `mutations` format: 'D30N, E95Q'
    (original AA + IMGT position + new AA), comma-separated."""
    return await call_opig(
        "mutate_sequence",
        {"sequence": sequence, "mutations": mutations, "chain_name": chain_name},
    )


# ---------------------------------------------------------------------------
# Humanness (Humatch)
# ---------------------------------------------------------------------------

@mcp.tool()
async def humatch_classify(
    heavy: Optional[str] = None,
    light: Optional[str] = None,
    csv_file: Optional[str] = None,
    heavy_col: str = "heavy",
    light_col: str = "light",
    name_col: Optional[str] = None,
) -> dict:
    """Score humanness with Humatch. Single mode: pass heavy + light -> cnn_h,
    cnn_l, cnn_p (0-1). Batch mode: pass csv_file. Thresholds: <0.5 low,
    0.5-0.8 moderate, >0.8 good, >0.9 excellent."""
    return await call_opig(
        "humatch_classify",
        {"heavy": heavy, "light": light, "csv_file": csv_file,
         "heavy_col": heavy_col, "light_col": light_col, "name_col": name_col},
    )


@mcp.tool()
async def humatch_humanise(
    heavy: Optional[str] = None,
    light: Optional[str] = None,
    csv_file: Optional[str] = None,
    heavy_col: str = "heavy",
    light_col: str = "light",
    output_file: Optional[str] = None,
    target_gene_H: Optional[str] = None,
    target_gene_L: Optional[str] = None,
) -> dict:
    """Humanise framework regions toward human germline while preserving CDRs
    (especially CDR-H3). Optional target_gene_H/target_gene_L (e.g. 'hv1',
    'hv3', 'kv1', 'kv3') steer toward a specific V-gene family for diversity."""
    return await call_opig(
        "humatch_humanise",
        {"heavy": heavy, "light": light, "csv_file": csv_file,
         "heavy_col": heavy_col, "light_col": light_col, "output_file": output_file,
         "target_gene_H": target_gene_H, "target_gene_L": target_gene_L},
    )


# ---------------------------------------------------------------------------
# Developability (TAP)
# ---------------------------------------------------------------------------

@mcp.tool()
async def run_tap(
    heavy: Optional[str] = None,
    light: Optional[str] = None,
    ncores: Optional[int] = None,
    antibodies: Optional[list[dict]] = None,
) -> dict:
    """Therapeutic Antibody Profiler. Single: heavy + light. Batch:
    antibodies=[{name, heavy, light}, ...]. Returns the five TAP metrics
    (L, PSH, PPC, PNC, SFvCSP) with green/amber/red flags and charge data."""
    return await call_opig(
        "run_tap",
        {"heavy": heavy, "light": light, "ncores": ncores, "antibodies": antibodies},
    )


# ---------------------------------------------------------------------------
# Structure & paratope
# ---------------------------------------------------------------------------

@mcp.tool()
async def predict_structure(
    heavy: Optional[str] = None,
    light: Optional[str] = None,
    output_name: Optional[str] = None,
    antibodies: Optional[list[dict]] = None,
) -> dict:
    """Predict Fv structure (ImmuneBuilder). Single: heavy + light -> pdb_file.
    Batch: antibodies=[{name, heavy, light}, ...]. Returns mean_bfactor
    (per-residue RMSPE in Angstrom; lower = more confident)."""
    return await call_opig(
        "predict_structure",
        {"heavy": heavy, "light": light, "output_name": output_name, "antibodies": antibodies},
    )


@mcp.tool()
async def run_paragraph(pdb_file: str, heavy_chain: str = "H", light_chain: str = "L") -> dict:
    """Predict the paratope (antigen-binding residues) from a structure.
    Returns binding_residues (probability >= 0.734). `pdb_file` is a structure
    reference returned by predict_structure / accepted by the OPIG service."""
    return await call_opig(
        "run_paragraph",
        {"pdb_file": pdb_file, "heavy_chain": heavy_chain, "light_chain": light_chain},
    )


@mcp.tool()
async def run_space2(pdb_files: list[str], cutoff: float = 1.25, n_jobs: int = -1) -> dict:
    """Cluster antibodies by structural CDR similarity (SPACE2). Needs >=2
    IMGT-numbered structures (chain IDs H/L). Returns cluster assignments."""
    return await call_opig(
        "run_space2",
        {"pdb_files": pdb_files, "cutoff": cutoff, "n_jobs": n_jobs},
    )


@mcp.tool()
async def run_itsflexible(
    pdb_file: str,
    chain: str = "H",
    resi_start: int = 107,
    resi_end: int = 116,
    predictor: str = "loop",
    ab_chains: Optional[str] = None,
) -> dict:
    """Classify CDR/loop conformational flexibility from a structure. Returns
    flexibility_score 0-1 (higher = more flexible). predictor='loop' (default)
    or 'anchors'. Pass ab_chains (e.g. 'HL') for antibodies."""
    return await call_opig(
        "run_itsflexible",
        {"pdb_file": pdb_file, "chain": chain, "resi_start": resi_start,
         "resi_end": resi_end, "predictor": predictor, "ab_chains": ab_chains},
    )


# ---------------------------------------------------------------------------
# Sequence design / diversity
# ---------------------------------------------------------------------------

@mcp.tool()
async def run_antifold(
    pdb_file: str,
    num_sequences: int = 10,
    temperature: float = 0.2,
    regions: str = "CDR1 CDR2 CDR3",
) -> dict:
    """Inverse-fold CDR (or other) regions from a structure (AntiFold). Use on
    CDR regions only — it proposes non-human framework residues. Returns
    generated sequences (VH/VL separated by '/'). temperature 0.10-0.30."""
    return await call_opig(
        "run_antifold",
        {"pdb_file": pdb_file, "num_sequences": num_sequences,
         "temperature": temperature, "regions": regions},
    )


@mcp.tool()
async def ablang_restore(
    sequence: str,
    chain_type: str = "heavy",
    mask_positions: Optional[list[int]] = None,
) -> dict:
    """AbLang v1 (single-chain, germline-biased). Restore missing/truncated
    residues. Mark missing with '*' in the sequence or pass mask_positions
    (1-indexed)."""
    return await call_opig(
        "ablang_restore",
        {"sequence": sequence, "chain_type": chain_type, "mask_positions": mask_positions},
    )


@mcp.tool()
async def ablang2_score(
    heavy: str,
    light: str,
    mask_positions_heavy: Optional[list[int]] = None,
    mask_positions_light: Optional[list[int]] = None,
) -> dict:
    """AbLang2 (paired VH/VL). Score residue likelihoods and, when positions
    are masked, get top-5 alternative residues per masked position. Used for
    framework diversity and model-based liability fixes."""
    return await call_opig(
        "ablang2_score",
        {"heavy": heavy, "light": light,
         "mask_positions_heavy": mask_positions_heavy,
         "mask_positions_light": mask_positions_light},
    )


@mcp.tool()
async def run_lichen(
    heavy: str,
    n: int = 10,
    germline_seed: Optional[list[str]] = None,
    filtering: Optional[list[str]] = None,
    custom_seed: Optional[str] = None,
    cdrs: Optional[list[str]] = None,
) -> dict:
    """Generate light chains for a given heavy chain (LICHEN). A generated
    light is SPECIFIC to its input heavy. germline_seed e.g. ['IGKV1'] steers
    the V-gene family; pass original light CDRs via `cdrs` to preserve binding;
    filtering e.g. ['redundancy','diversity','ANARCII','Humatch','AbLang2']."""
    return await call_opig(
        "run_lichen",
        {"heavy": heavy, "n": n, "germline_seed": germline_seed,
         "filtering": filtering, "custom_seed": custom_seed, "cdrs": cdrs},
    )


@mcp.tool()
async def run_piggen(
    heavy: Optional[str] = None,
    light: Optional[str] = None,
    n: int = 10,
    temperature: float = 1.2,
    developable: bool = False,
) -> dict:
    """Generate antibody chains (p-IgGen). heavy only -> generate light;
    light only -> generate heavy; neither -> de novo; both -> score.
    developable=True uses the developability-optimized model. Cannot preserve
    CDRs when generating a chain de novo."""
    return await call_opig(
        "run_piggen",
        {"heavy": heavy, "light": light, "n": n,
         "temperature": temperature, "developable": developable},
    )


# ---------------------------------------------------------------------------
# Search (KA-Search)
# ---------------------------------------------------------------------------

@mcp.tool()
async def run_kasearch(
    sequences: list[str],
    chain: str = "Heavy",
    species: str = "Any",
    regions: Optional[list[str]] = None,
    length_matched: Optional[list[bool]] = None,
    keep_best_n: int = 10,
    database: Optional[str] = None,
    local_oas_path: Optional[str] = None,
) -> dict:
    """Search OAS for similar antibodies (KA-Search). regions: ['whole'],
    ['cdrs'], or ['cdr3']. database/local_oas_path select the OAS mirror;
    leave unset to use the OPIG service default."""
    return await call_opig(
        "run_kasearch",
        {"sequences": sequences, "chain": chain, "species": species,
         "regions": regions or ["whole"],
         "length_matched": length_matched if length_matched is not None else [False],
         "keep_best_n": keep_best_n, "database": database, "local_oas_path": local_oas_path},
    )


if __name__ == "__main__":
    import os

    # stdio (default) for a local MCP client; streamable-http / sse for a
    # remote agent or your hosted webserver.
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    mcp.run(transport=transport)
