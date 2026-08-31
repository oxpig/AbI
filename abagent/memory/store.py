"""Flat-file (JSON) antibody memory store — save/recall/list/compare by name."""

import json
import os

from abagent.core.env import MEMORY_FILE


def _load_memory() -> dict:
    """Load antibody memory from JSON file."""
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}


def _save_memory(memory: dict):
    """Save antibody memory to JSON file."""
    with open(MEMORY_FILE, 'w') as f:
        json.dump(memory, f, indent=2)


def execute_memory_store(name: str, heavy: str = None, light: str = None, scores: dict = None) -> dict:
    """Store antibody information in memory."""
    memory = _load_memory()

    entry = {"name": name}
    if heavy:
        entry["heavy"] = heavy
    if light:
        entry["light"] = light
    if scores:
        entry["scores"] = scores

    memory[name] = entry
    _save_memory(memory)

    return {"success": True, "message": f"Stored antibody '{name}' in memory", "entry": entry}


def execute_memory_recall(name: str) -> dict:
    """Recall a stored antibody from memory."""
    memory = _load_memory()

    if name not in memory:
        return {"success": False, "error": f"Antibody '{name}' not found in memory"}

    return {"success": True, "antibody": memory[name]}


def execute_memory_list() -> dict:
    """List all stored antibodies in memory."""
    memory = _load_memory()

    if not memory:
        return {"success": True, "antibodies": [], "message": "No antibodies stored in memory"}

    antibodies = []
    for name, data in memory.items():
        summary = {"name": name}
        if "scores" in data and data["scores"]:
            if "cnn_p" in data["scores"]:
                summary["cnn_p"] = data["scores"]["cnn_p"]
        antibodies.append(summary)

    return {"success": True, "antibodies": antibodies, "count": len(antibodies)}


def execute_memory_compare(name1: str, name2: str) -> dict:
    """Compare two stored antibodies."""
    memory = _load_memory()

    if name1 not in memory:
        return {"success": False, "error": f"Antibody '{name1}' not found in memory"}
    if name2 not in memory:
        return {"success": False, "error": f"Antibody '{name2}' not found in memory"}

    ab1 = memory[name1]
    ab2 = memory[name2]

    comparison = {
        "antibody1": {"name": name1, "data": ab1},
        "antibody2": {"name": name2, "data": ab2}
    }

    # Compare scores if available
    if "scores" in ab1 and "scores" in ab2:
        score_diff = {}
        for key in set(ab1["scores"].keys()) | set(ab2["scores"].keys()):
            v1 = ab1["scores"].get(key)
            v2 = ab2["scores"].get(key)
            if v1 is not None and v2 is not None and isinstance(v1, (int, float)) and isinstance(v2, (int, float)):
                score_diff[key] = {"ab1": v1, "ab2": v2, "difference": v2 - v1}
        comparison["score_comparison"] = score_diff

    return {"success": True, "comparison": comparison}
