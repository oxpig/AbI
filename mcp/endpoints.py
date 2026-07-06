"""
OPIG web-endpoint configuration + HTTP adapter for the MCP server.

This is the ONLY file you should normally need to edit. It maps each tool name
to the OPIG web service that actually does the work. The MCP server (server.py)
never runs antibody tools locally — it just POSTs to the URLs configured here.

Nothing here is Claude-specific. This is a plain HTTP client.

------------------------------------------------------------------------------
TO WIRE THIS UP:
  1. Set OPIG_BASE_URL (env var) to the root of your OPIG tool API.
  2. Fill in ENDPOINTS below with the real path for each tool you expose.
     Leave a tool as None to have the MCP server report it as "not available"
     instead of calling a placeholder URL.
  3. Confirm each OPIG service is a real callable API (accepts a POST and
     returns JSON) — an interactive webpage is NOT enough.
  4. Adjust build_payload()/parse_response() if a given service expects a
     different request/response shape than the default (POST JSON in, JSON out).
------------------------------------------------------------------------------
"""

import os
import httpx

# Root of the OPIG tool API. Override with the OPIG_BASE_URL env var.
OPIG_BASE_URL = os.environ.get("OPIG_BASE_URL", "https://CHANGE-ME.opig.example/api")

# Optional bearer token if the OPIG services require auth.
OPIG_API_KEY = os.environ.get("OPIG_API_KEY")

# Per-call timeout (seconds). Structure prediction / LICHEN can be slow.
HTTP_TIMEOUT = float(os.environ.get("OPIG_HTTP_TIMEOUT", "600"))

# ---------------------------------------------------------------------------
# Tool name -> OPIG endpoint path (relative to OPIG_BASE_URL).
# Replace every "/CHANGE-ME/..." with the real path. Set a value to None to
# disable a tool until its endpoint exists.
# ---------------------------------------------------------------------------
ENDPOINTS = {
    "anarci_number":          "/CHANGE-ME/anarci/number",
    "humatch_classify":       "/CHANGE-ME/humatch/classify",
    "humatch_humanise":       "/CHANGE-ME/humatch/humanise",
    "predict_structure":      "/CHANGE-ME/immunebuilder/predict",
    "run_tap":                "/CHANGE-ME/tap/run",
    "run_antifold":           "/CHANGE-ME/antifold/run",
    "check_liabilities":      "/CHANGE-ME/liabilities/check",
    "suggest_liability_fixes":"/CHANGE-ME/liabilities/suggest_fixes",
    "mutate_sequence":        "/CHANGE-ME/mutate",
    "ablang_restore":         "/CHANGE-ME/ablang/restore",
    "ablang2_score":          "/CHANGE-ME/ablang2/score",
    "run_lichen":             "/CHANGE-ME/lichen/run",
    "run_piggen":             "/CHANGE-ME/piggen/run",
    "run_space2":             "/CHANGE-ME/space2/cluster",
    "run_paragraph":          "/CHANGE-ME/paragraph/predict",
    "run_itsflexible":        "/CHANGE-ME/itsflexible/run",
    "run_scalop":             "/CHANGE-ME/scalop/assign",
    "run_kasearch":           "/CHANGE-ME/kasearch/search",
}


def build_payload(tool: str, args: dict) -> dict:
    """
    Turn the MCP tool arguments into the JSON body the OPIG service expects.
    Default: drop None values and send the rest verbatim. Override per tool
    here if a service wants a different field layout.
    """
    return {k: v for k, v in args.items() if v is not None}


def parse_response(tool: str, data: dict) -> dict:
    """
    Normalize an OPIG service response into the dict returned to the agent.
    Default: pass through unchanged. Override per tool if a service nests its
    real payload (e.g. {"result": {...}}).
    """
    return data


async def call_opig(tool: str, args: dict) -> dict:
    """POST to the configured OPIG endpoint for `tool` and return parsed JSON."""
    path = ENDPOINTS.get(tool)
    if not path or "CHANGE-ME" in path:
        return {
            "status": "error",
            "errors": [
                f"No OPIG endpoint configured for '{tool}'. "
                f"Set ENDPOINTS['{tool}'] in endpoints.py to the real URL path."
            ],
        }

    url = OPIG_BASE_URL.rstrip("/") + path
    headers = {"Content-Type": "application/json"}
    if OPIG_API_KEY:
        headers["Authorization"] = f"Bearer {OPIG_API_KEY}"

    body = build_payload(tool, args)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        try:
            resp = await client.post(url, json=body, headers=headers)
            resp.raise_for_status()
            return parse_response(tool, resp.json())
        except httpx.HTTPStatusError as e:
            return {
                "status": "error",
                "errors": [
                    f"OPIG '{tool}' returned HTTP {e.response.status_code}: "
                    f"{e.response.text[:500]}"
                ],
            }
        except Exception as e:  # network error, bad JSON, timeout, etc.
            return {"status": "error", "errors": [f"OPIG '{tool}' call failed: {e!r}"]}
