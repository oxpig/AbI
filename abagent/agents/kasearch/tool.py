"""KA-Search — rapid antibody sequence identity search over OAS."""

import os


def execute_run_kasearch(sequences: list, chain: str = "Heavy", species: str = "Any",
                         regions: list = None, length_matched: list = None,
                         keep_best_n: int = 10,
                         database: str = "/opig-shared/datasets/kasearch/oasdb_tiny_20230111",
                         local_oas_path: str = "/opig-shared/datasets/oas/unpaired/",
                         n_jobs: int = None) -> dict:
    """Search OAS database for similar antibody sequences using KA-Search.

    Defaults point at the shared OPIG mirrors:
      database        — pre-aligned OAS slice (tiny by default; swap to
                        oasdb_small_20230111 or oasdb_20230111 for wider search)
      local_oas_path  — per-study OAS CSVs used by get_meta(); pointing at the
                        shared mirror avoids HTTP 404s when studies have been
                        retired on the live OAS server. Pass None to fall back
                        to the live OAS web service.
      n_jobs          — parallelises get_meta, which dominates runtime (the DB
                        scan is serial upstream). None picks min(cores, 8).
    """
    try:
        from kasearch import EasySearch

        if regions is None:
            regions = ["whole"]
        if length_matched is None:
            length_matched = [False]
        if n_jobs is None:
            n_jobs = min(len(os.sched_getaffinity(0)), 8)

        if not isinstance(sequences, list):
            sequences = [sequences]

        results = EasySearch(
            query=sequences,
            keep_best_n=keep_best_n,
            database_path=database,
            allowed_chain=chain,
            allowed_species=species,
            regions=regions,
            length_matched=length_matched,
            local_oas_path=local_oas_path,
            n_jobs=n_jobs,
        )

        # Parse results
        search_results = []
        if hasattr(results, 'iterrows'):
            for _, row in results.iterrows():
                entry = {}
                for col in results.columns:
                    val = row[col]
                    if hasattr(val, 'item'):
                        val = val.item()
                    elif hasattr(val, 'tolist'):
                        val = val.tolist()
                    entry[col] = val
                search_results.append(entry)
        elif isinstance(results, list):
            search_results = results
        else:
            search_results = [str(results)]

        return {
            "success": True,
            "n_queries": len(sequences),
            "chain": chain,
            "species": species,
            "regions": regions,
            "database": database,
            "local_oas_path": local_oas_path,
            "keep_best_n": keep_best_n,
            "n_jobs": n_jobs,
            "results": search_results
        }

    except ImportError:
        return {"success": False, "error": "KA-Search not installed. Install with: pip install kasearch"}
    except Exception as e:
        return {"success": False, "error": str(e)}
