"""SPACE2 — structure-based CDR clustering."""

import os


def execute_run_space2(pdb_files: list, cutoff: float = 1.25, n_jobs: int = -1,
                       d_metric: str = "rmsd", length_tolerance="same_length_only") -> dict:
    """Cluster antibodies by structural CDR similarity using SPACE2.

    length_tolerance: "same_length_only" (default), or an array of one tolerance
        per CDR (H1-3, L1-3). This, not d_metric, decides whether antibodies of
        differing CDR length are compared at all.
    d_metric: "rmsd" (default) or "dtw". rmsd rejects a length_tolerance above 1.
    """
    try:
        # SPACE2's rmsd kernel is @njit(cache=True) and takes a dispatcher as an
        # argument; numba's on-disk overload cache then fails to pickle the key
        # ("ReferenceError: underlying object has vanished"), which kills clustering
        # on larger batches. Disable the on-disk cache save (keeps in-memory JIT).
        import numba.core.caching as _nc
        _nc.Cache.save_overload = lambda self, sig, data: None

        import SPACE2

        # Validate input files exist
        missing = [f for f in pdb_files if not os.path.exists(f)]
        if missing:
            return {"success": False,
                    "error": f"PDB files not found: {missing}"}

        if len(pdb_files) < 2:
            return {"success": False, "error": "SPACE2 requires at least 2 PDB files for clustering"}

        # Run clustering
        clustered_df = SPACE2.agglomerative_clustering(
            pdb_files, cutoff=cutoff, n_jobs=n_jobs,
            d_metric=d_metric, length_tolerance=length_tolerance,
        )

        # Convert DataFrame to list of dicts
        clusters = []
        for _, row in clustered_df.iterrows():
            clusters.append({
                "id": str(row.get("ID", "")),
                "cluster_by_length": str(row.get("cluster_by_length", "")),
                "cluster_by_rmsd": str(row.get("cluster_by_rmsd", ""))
            })

        # Count unique clusters
        unique_clusters = len(set(c["cluster_by_rmsd"] for c in clusters))

        # Save results
        from datetime import datetime
        import uuid
        output_file = f"space2_clusters_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.csv"
        clustered_df.to_csv(output_file, index=False)

        return {
            "success": True,
            "n_antibodies": len(pdb_files),
            "n_clusters": unique_clusters,
            "cutoff": cutoff,
            "d_metric": d_metric,
            "clusters": clusters,
            "output_file": os.path.abspath(output_file)
        }

    except ImportError:
        return {"success": False, "error": "SPACE2 not installed. Install with: pip install git+https://github.com/oxpig/SPACE2.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}
