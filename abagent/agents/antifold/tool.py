"""AntiFold — inverse folding for CDR sequence variant generation from structure."""

import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

# AntiFold's --seed is a no-op: sample_pdbs() hardcodes seed=42 into
# get_pdbs_logits() and never passes it to the sampler (antifold/main.py:218),
# so every run returns identical sequences. Seed the sampler ourselves.
_ANTIFOLD_SEEDED_DRIVER = r'''
import sys
import antifold.main as M
import antifold.antiscripts as A

_seed = int(sys.argv.pop(1))
_sample = M.sample_from_df_logits


def _seeded(*args, **kwargs):
    A.seed_everything(_seed)
    return _sample(*args, **kwargs)


M.sample_from_df_logits = _seeded
M.main(M.cmdline_args())
'''


def execute_run_antifold(pdb_file: str, num_sequences: int = 10, temperature: float = 0.2,
                         regions: str = "CDR1 CDR2 CDR3", seed: int = None) -> dict:
    """Execute AntiFold inverse folding to generate sequence variants.

    seed: None draws a fresh one per call, returned as `seed`.
    """
    pdb_file = os.path.abspath(pdb_file)
    if not os.path.exists(pdb_file):
        return {"success": False, "error": f"PDB file not found: {pdb_file}"}

    try:
        import random
        import time
        from datetime import datetime
        output_dir = f"antifold_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        Path(output_dir).mkdir(exist_ok=True, parents=True)

        seed = random.randrange(1, 2 ** 31 - 1) if seed is None else int(seed)

        driver = os.path.join(output_dir, "_antifold_seeded.py")
        with open(driver, "w") as f:
            f.write(_ANTIFOLD_SEEDED_DRIVER)

        cmd = [
            sys.executable, driver, str(seed),
            "--pdb_file", pdb_file,
            "--heavy_chain", "H",
            "--light_chain", "L",
            "--num_seq_per_target", str(num_sequences),
            "--sampling_temp", str(temperature),
            "--regions", regions,
            "--seed", str(seed),
            "--out_dir", output_dir
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            return {"success": False, "error": result.stderr}

        # Find output files
        fasta_files = list(Path(output_dir).glob("*.fasta"))
        csv_files = list(Path(output_dir).glob("*.csv"))

        # AntiFold's other output: per-residue log-likelihoods over all 20 AAs, plus
        # `perplexity` — its inverse-folding tolerance, higher = more mutable. Surface
        # the path and the tolerance column; the 20 logit columns stay in the file.
        csv_file = str(csv_files[0]) if csv_files else None
        tolerance = {}
        if csv_file:
            try:
                import csv as _csv
                with open(csv_file) as fh:
                    for r in _csv.DictReader(fh):
                        tolerance.setdefault(r["pdb_chain"], {})[r["pdb_posins"]] = float(r["perplexity"])
            except Exception:
                tolerance = {}

        if not fasta_files:
            return {"success": False, "error": "No FASTA output generated"}

        # First FASTA record is the input sequence; sampled designs carry "sample=".
        parental = None
        sequences = []
        with open(fasta_files[0]) as f:
            content = f.read()
            for entry in content.split(">")[1:]:
                lines = entry.strip().split("\n")
                header = lines[0]
                record = {"header": header, "sequence": "".join(lines[1:])}
                for key, cast in (("score", float), ("global_score", float),
                                  ("seq_recovery", float), ("mutations", int)):
                    m = re.search(rf"\b{key}=([-\d.]+)", header)
                    if m:
                        try:
                            record[key] = cast(m.group(1))
                        except ValueError:
                            pass
                if "sample=" in header:
                    sequences.append(record)
                elif parental is None:
                    parental = record

        notes = []
        if len(sequences) != num_sequences:
            notes.append(f"{len(sequences)}/{num_sequences} sampled designs parsed "
                         f"from {os.path.basename(str(fasta_files[0]))}")

        return {
            "success": True,
            "output_dir": output_dir,
            "fasta_file": str(fasta_files[0]),
            "csv_file": csv_file,
            "position_tolerance": tolerance,
            "seed": seed,
            "temperature": temperature,
            "regions": regions,
            "num_variants": len(sequences),
            "sequences": sequences,
            "parental": parental,
            "notes": notes
        }

    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Timeout - AntiFold took longer than 5 minutes"}
    except ImportError:
        return {"success": False, "error": "AntiFold not installed. Install with: pip install antifold"}
    except Exception as e:
        return {"success": False, "error": str(e)}
