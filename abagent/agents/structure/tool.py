"""ABodyBuilder2 (ImmuneBuilder) — antibody structure prediction."""

import os
import subprocess
import sys
import uuid
from pathlib import Path


def _parse_mean_bfactor(pdb_file: str) -> float:
    """Parse per-residue B-factors from PDB and return mean. Lower = higher confidence."""
    bfactors = {}
    with open(pdb_file) as f:
        for line in f:
            if line[:4] == "ATOM":
                res_id = line[21:27]  # chain + resSeq
                if res_id not in bfactors:
                    bfactors[res_id] = float(line[60:66])
    return sum(bfactors.values()) / len(bfactors) if bfactors else None


def execute_predict_structure(heavy: str = None, light: str = None, output_name: str = None,
                               antibodies: list = None) -> dict:
    """Execute ABodyBuilder2 to predict antibody structure. Supports single or batch mode."""

    # Batch mode: list of antibodies (uses Python API for efficiency)
    if antibodies:
        try:
            from ImmuneBuilder import ABodyBuilder2
            predictor = ABodyBuilder2()

            import time
            from datetime import datetime
            output_dir = f"structures_batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
            Path(output_dir).mkdir(exist_ok=True, parents=True)

            results = []
            for ab in antibodies:
                ab_name = ab.get("name", f"antibody_{len(results)+1}")
                ab_heavy = ab.get("heavy")
                ab_light = ab.get("light")

                if not ab_heavy or not ab_light:
                    results.append({"name": ab_name, "success": False, "error": "Missing heavy or light chain"})
                    continue

                try:
                    sequences = {"H": ab_heavy, "L": ab_light}
                    structure = predictor.predict(sequences)
                    output_pdb = os.path.join(output_dir, f"{ab_name}.pdb")
                    structure.save(output_pdb)
                    result_entry = {
                        "name": ab_name,
                        "success": True,
                        "pdb_file": os.path.abspath(output_pdb)
                    }
                    mean_bf = _parse_mean_bfactor(output_pdb)
                    if mean_bf is not None:
                        result_entry["mean_bfactor"] = round(mean_bf, 3)
                    results.append(result_entry)
                except Exception as e:
                    results.append({"name": ab_name, "success": False, "error": str(e)})

            successful = sum(1 for r in results if r.get("success"))
            return {
                "success": True,
                "mode": "batch",
                "output_dir": os.path.abspath(output_dir),
                "total": len(antibodies),
                "successful": successful,
                "failed": len(antibodies) - successful,
                "results": results
            }

        except ImportError:
            return {"success": False, "error": "ImmuneBuilder not installed. Install with: pip install ImmuneBuilder"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # Single mode: direct sequences (uses CLI)
    elif heavy and light:
        venv_bin = os.path.dirname(sys.executable)
        abodybuilder = os.path.join(venv_bin, "ABodyBuilder2")

        if not os.path.exists(abodybuilder):
            # Try Python API as fallback
            try:
                from ImmuneBuilder import ABodyBuilder2
                predictor = ABodyBuilder2()

                from datetime import datetime
                if output_name:
                    output_pdb = f"{output_name}.pdb"
                else:
                    output_pdb = f"antibody_structure_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.pdb"

                sequences = {"H": heavy, "L": light}
                structure = predictor.predict(sequences)
                structure.save(output_pdb)

                result = {
                    "success": True,
                    "mode": "single",
                    "pdb_file": os.path.abspath(output_pdb),
                    "file_size_bytes": os.path.getsize(output_pdb)
                }
                mean_bf = _parse_mean_bfactor(output_pdb)
                if mean_bf is not None:
                    result["mean_bfactor"] = round(mean_bf, 3)
                return result
            except ImportError:
                return {"success": False, "error": f"ABodyBuilder2 CLI not found and ImmuneBuilder not installed"}
            except Exception as e:
                return {"success": False, "error": str(e)}

        # Generate output filename
        from datetime import datetime
        if output_name:
            output_pdb = f"{output_name}.pdb"
        else:
            output_pdb = f"antibody_structure_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.pdb"

        try:
            result = subprocess.run(
                [abodybuilder, "--heavy", heavy, "--light", light, "--output", output_pdb],
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes
            )

            if result.returncode != 0:
                return {"success": False, "error": result.stderr}

            if not os.path.exists(output_pdb):
                return {"success": False, "error": "PDB file was not created"}

            file_size = os.path.getsize(output_pdb)
            result = {
                "success": True,
                "mode": "single",
                "pdb_file": os.path.abspath(output_pdb),
                "file_size_bytes": file_size
            }
            mean_bf = _parse_mean_bfactor(output_pdb)
            if mean_bf is not None:
                result["mean_bfactor"] = round(mean_bf, 3)
            return result

        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Timeout - Structure prediction took longer than 5 minutes"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    else:
        return {"success": False, "error": "Must provide either (heavy + light) or antibodies list"}
