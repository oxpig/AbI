"""Keep package-downloaded model weights in the cache, not inside the venv.

Four packages fetch their own weights on first use and write them *inside*
site-packages. Two problems follow:

  1. `uv sync` rebuilds the environment and deletes them. They are not in the
     lockfile and never were, so a reproducible install silently loses ~1.5 GB
     of weights.
  2. AntiFold and AbLang1 download from opig.stats.ox.ac.uk, which is IPv4-only
     (its AAAA record is an IPv4-mapped address). On clusters whose compute
     nodes have no IPv4 route, the first call dies on a connection timeout
     after the job has already waited in the queue. AbLang2 and ABodyBuilder2
     come from Zenodo and are not affected.

The fix is the same for both: hold the weights in ~/.cache/abai/weights and
symlink the location each package looks in. Downloading needs network;
re-creating a symlink does not. So after `uv sync` wipes the environment,
restoring is instant and offline.

Rather than re-implement each download, `fetch` triggers the package's own
first-use path and then relocates the result. That keeps their extraction and
validation logic, and costs nothing when the weights are already on disk --
they are simply moved into the cache and linked back.

    python -m abai_weights status     what is cached, linked, or missing
    python -m abai_weights fetch      download what is missing, then relocate
    python -m abai_weights relink     offline: re-link what is already cached
"""

from __future__ import annotations

import argparse
import importlib.util  # not just `importlib`: the submodule needs importing
import os
import shutil
import sys
from pathlib import Path

import abai_config


class _Managed:
    __slots__ = ("name", "cache", "probe", "needs_ipv4", "what", "_where", "_warm")

    def __init__(self, name, cache, probe, needs_ipv4, what, where, warm):
        self.name = name
        self.cache = cache          # directory under the cache root
        self.probe = probe          # a file that must exist inside it
        self.needs_ipv4 = needs_ipv4
        self.what = what
        self._where = where         # -> Path the package looks in
        self._warm = warm           # triggers the package's own download

    def where(self) -> Path:
        return self._where()

    def warm(self):
        return self._warm()


def _pkg_dir(module: str) -> Path:
    spec = importlib.util.find_spec(module)
    if spec is None or not spec.origin:
        raise RuntimeError(f"{module} is not installed")
    return Path(spec.origin).parent


def _site_packages() -> Path:
    # AntiFold writes to <site-packages>/models, i.e. one level above its own
    # package directory (see antifold/antiscripts.py: load_model).
    return _pkg_dir("antifold").parent


def _warm_antifold():
    from antifold.antiscripts import load_model
    load_model()


def _warm_ablang(chain):
    def go():
        import ablang
        ablang.pretrained(chain)
    return go


def _warm_ablang2():
    import ablang2
    ablang2.pretrained(model_to_use="ablang2-paired")


def _warm_abb2():
    from ImmuneBuilder import ABodyBuilder2
    ABodyBuilder2()


MANAGED = {
    "antifold": _Managed(
        name="antifold",
        cache="weights/antifold",
        probe="model.pt",
        needs_ipv4=True,
        what="AntiFold weights (541 MB)",
        where=lambda: _site_packages() / "models",
        warm=_warm_antifold,
    ),
    "ablang1-heavy": _Managed(
        name="ablang1-heavy",
        cache="weights/ablang1-heavy",
        probe="amodel.pt",
        needs_ipv4=True,
        what="AbLang heavy-chain weights",
        where=lambda: _pkg_dir("ablang") / "model-weights-heavy",
        warm=_warm_ablang("heavy"),
    ),
    "ablang1-light": _Managed(
        name="ablang1-light",
        cache="weights/ablang1-light",
        probe="amodel.pt",
        needs_ipv4=True,
        what="AbLang light-chain weights",
        where=lambda: _pkg_dir("ablang") / "model-weights-light",
        warm=_warm_ablang("light"),
    ),
    "ablang2-paired": _Managed(
        name="ablang2-paired",
        cache="weights/ablang2-paired",
        probe="model.pt",
        needs_ipv4=False,
        what="AbLang2 paired weights (Zenodo)",
        where=lambda: _pkg_dir("ablang2") / "model-weights-ablang2-paired",
        warm=_warm_ablang2,
    ),
    "abodybuilder2": _Managed(
        name="abodybuilder2",
        cache="weights/abodybuilder2",
        probe="antibody_model_1",
        needs_ipv4=False,
        what="ABodyBuilder2 weights (Zenodo)",
        where=lambda: _pkg_dir("ImmuneBuilder") / "trained_model",
        warm=_warm_abb2,
    ),
}


def cache_dir(item: _Managed) -> Path:
    return abai_config.cache_root() / item.cache


def is_cached(item: _Managed) -> bool:
    return (cache_dir(item) / item.probe).exists()


def is_linked(item: _Managed) -> bool:
    """True when the package's location points at our cache copy."""
    try:
        where = item.where()
    except RuntimeError:
        return False
    if not where.is_symlink():
        return False
    return where.resolve() == cache_dir(item).resolve()


def has_weights_in_place(item: _Managed) -> bool:
    """True when the package would find its weights, linked or not."""
    try:
        return (item.where() / item.probe).exists()
    except RuntimeError:
        return False


def _relocate(item: _Managed) -> str:
    """Move an existing in-package copy into the cache, then link it back."""
    where = item.where()
    target = cache_dir(item)
    target.parent.mkdir(parents=True, exist_ok=True)

    if where.is_symlink():
        where.unlink()
    elif where.is_dir():
        if target.exists():
            shutil.rmtree(where)          # cache already holds it
        else:
            shutil.move(str(where), str(target))

    where.parent.mkdir(parents=True, exist_ok=True)
    where.symlink_to(target, target_is_directory=True)
    return f"{where} -> {target}"


def relink(names=None) -> list:
    """Offline: point each package at its cached weights. No network."""
    done = []
    for name in names or MANAGED:
        item = MANAGED[name]
        if not is_cached(item):
            done.append((name, "skipped", "not in cache"))
            continue
        if is_linked(item):
            done.append((name, "ok", "already linked"))
            continue
        done.append((name, "linked", _relocate(item)))
    return done


def fetch(names=None) -> list:
    """Download what is missing, then move everything into the cache."""
    done = []
    for name in names or MANAGED:
        item = MANAGED[name]

        if is_linked(item) and is_cached(item):
            done.append((name, "ok", "already cached and linked"))
            continue

        if is_cached(item):
            done.append((name, "linked", _relocate(item)))
            continue

        if not has_weights_in_place(item):
            try:
                item.warm()
            except Exception as exc:
                hint = ""
                if item.needs_ipv4:
                    hint = (" - this one downloads from opig.stats.ox.ac.uk, "
                            "which is IPv4-only; run it somewhere with IPv4 "
                            "egress, such as a login node")
                done.append((name, "failed", f"{type(exc).__name__}: {exc}{hint}"))
                continue

        done.append((name, "fetched", _relocate(item)))
    return done


def status() -> list:
    rows = []
    for name, item in MANAGED.items():
        rows.append({
            "name": name,
            "what": item.what,
            "cached": is_cached(item),
            "linked": is_linked(item),
            "in_place": has_weights_in_place(item),
            "needs_ipv4": item.needs_ipv4,
            "cache": str(cache_dir(item)),
        })
    return rows


def missing() -> list:
    """Names the tools cannot run without. Cheap enough for a preflight."""
    return [r["name"] for r in status() if not r["in_place"]]


def ensure(names) -> list:
    """Put each asset where its package looks; return what is truly absent.

    Re-linking from the cache is offline and instant, so this silently repairs
    the common case: `uv sync` rebuilt the environment and wiped the weights
    out of site-packages while the cache still holds them. Only a genuine
    absence is reported back.
    """
    absent = []
    for name in names:
        item = MANAGED[name]
        if has_weights_in_place(item):
            continue
        if is_cached(item):
            _relocate(item)
            continue
        absent.append(name)
    return absent


def absent_result(absent) -> dict:
    """Shape missing weights as the {'success': False, ...} dict tools return."""
    lines = []
    for name in absent:
        item = MANAGED[name]
        where = " (download it somewhere with IPv4 egress, such as a login " \
                "node: opig.stats.ox.ac.uk has no IPv6)" if item.needs_ipv4 else ""
        lines.append(f"  {name}: {item.what}{where}")
    return {
        "success": False,
        "error": (
            "Model weights are not available:\n" + "\n".join(lines) +
            "\n\nFetch them with:\n"
            "  PYTHONPATH=$AbAI_HOME $AbAI_PYTHON -m abai_weights fetch\n"
            f"They are cached under {abai_config.cache_root()}, so this is a "
            "one-time download."
        ),
    }


def _print_status():
    print(f"cache: {abai_config.cache_root()}\n")
    for r in status():
        if r["in_place"] and r["linked"]:
            mark, note = "OK     ", "cached and linked"
        elif r["in_place"]:
            mark, note = "LOOSE  ", "present inside the venv - `fetch` moves it to the cache"
        elif r["cached"]:
            mark, note = "UNLINKED", "in the cache but not linked - run `relink`"
        else:
            mark, note = "MISSING", "run `fetch`" + (" on a host with IPv4" if r["needs_ipv4"] else "")
        print(f"{mark} {r['name']:<16} {note}")
        print(f"        {r['what']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=["status", "fetch", "relink"],
                        nargs="?", default="status")
    parser.add_argument("names", nargs="*", help="limit to these assets")
    args = parser.parse_args(argv)

    names = args.names or None
    if names:
        unknown = [n for n in names if n not in MANAGED]
        if unknown:
            parser.error(f"unknown asset(s): {', '.join(unknown)}")

    if args.action == "status":
        _print_status()
        return 0

    results = fetch(names) if args.action == "fetch" else relink(names)
    for name, outcome, detail in results:
        print(f"{outcome.upper():<8} {name}: {detail}")
    print()
    _print_status()
    return 1 if any(o == "failed" for _, o, _ in results) else 0


if __name__ == "__main__":
    sys.exit(main())
