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

The fix is the same for both: hold the weights in ~/.cache/abi/weights and
symlink the location each package looks in. Downloading needs network;
re-creating a symlink does not. So after `uv sync` wipes the environment,
restoring is instant and offline.

Rather than re-implement each download, `fetch` triggers the package's own
first-use path and then relocates the result. That keeps their extraction and
validation logic, and costs nothing when the weights are already on disk --
they are simply moved into the cache and linked back.

    python -m abi_weights status     what is cached, linked, or missing
    python -m abi_weights fetch      download what is missing, then relocate
    python -m abi_weights relink     offline: re-link what is already cached
"""

from __future__ import annotations

import argparse
import importlib.util  # not just `importlib`: the submodule needs importing
import os
import shutil
import sys
from pathlib import Path

import abi_config


OPIG_HOST = "opig.stats.ox.ac.uk"
ZENODO_HOST = "zenodo.org"


class _Managed:
    __slots__ = ("name", "cache", "probe", "needs_ipv4", "host", "what",
                 "_where", "_warm")

    def __init__(self, name, cache, probe, needs_ipv4, what, where, warm):
        self.name = name
        self.cache = cache          # directory under the cache root
        self.probe = probe          # a file that must exist inside it
        self.needs_ipv4 = needs_ipv4
        # Where the package's own download goes, probed before fetching on
        # first use. The IPv4-only ones are exactly the OPIG-hosted ones.
        self.host = OPIG_HOST if needs_ipv4 else ZENODO_HOST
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


def _present(path: Path) -> bool:
    """A weight file counts only when it is non-empty.

    ImmuneBuilder's wheel ships zero-byte placeholders named exactly like its
    weight files (antibody_model_1, ...), so `exists()` alone reports weights
    that were never downloaded.
    """
    try:
        return path.is_dir() or path.stat().st_size > 0
    except OSError:
        return False


def _drop_placeholders(where: Path):
    """Delete zero-byte files before a package downloads over them.

    uv installs by hard-linking from its cache, so a package that writes its
    weights into a placeholder in place writes into uv's cache copy as well.
    A fresh file has a fresh inode.
    """
    if where.is_dir() and not where.is_symlink():
        for f in where.iterdir():
            if f.is_file() and f.stat().st_size == 0 and not f.name.startswith("."):
                f.unlink()


def cache_dir(item: _Managed) -> Path:
    return abi_config.cache_root() / item.cache


def is_cached(item: _Managed) -> bool:
    return _present(cache_dir(item) / item.probe)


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
        return _present(item.where() / item.probe)
    except RuntimeError:
        return False


def _legacy_dirs(item: _Managed) -> list:
    """Where installs from before the AbAI -> AbI rename kept this asset."""
    roots = [Path.home() / ".cache" / "abai"]
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg:
        roots.insert(0, Path(xdg).expanduser() / "abai")
    return [r / item.cache for r in roots]


def _adopt(item: _Managed, source: Path):
    """Move a complete copy found elsewhere into our cache."""
    target = cache_dir(item)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        shutil.rmtree(target)       # not cached, so placeholders or partial
    shutil.move(str(source), str(target))


def _adopt_legacy(item: _Managed) -> bool:
    """Take over weights an older install downloaded. Offline."""
    for old in _legacy_dirs(item):
        if old.resolve() != cache_dir(item).resolve() and _present(old / item.probe):
            _adopt(item, old)
            return True
    return False


def _relocate(item: _Managed) -> str:
    """Move an existing in-package copy into the cache, then link it back.

    Never leaves a dangling link: a link pointing at weights somewhere else
    (an older cache root) has them moved here first, and the cache directory
    is created even when there is nothing to move, because some packages
    (ImmuneBuilder) download into it without creating it.
    """
    where = item.where()
    target = cache_dir(item)
    target.parent.mkdir(parents=True, exist_ok=True)

    if where.is_symlink():
        elsewhere = Path(os.path.realpath(where))
        if (not is_cached(item) and elsewhere != target.resolve()
                and _present(elsewhere / item.probe)):
            _adopt(item, elsewhere)
        where.unlink()
    elif where.is_dir():
        if target.exists() and not is_cached(item):
            # Older versions could move ImmuneBuilder's empty placeholders
            # into the cache. They are not weights; the copy here may be.
            shutil.rmtree(target)
        if target.exists():
            shutil.rmtree(where)          # cache already holds it
        else:
            shutil.move(str(where), str(target))

    target.mkdir(parents=True, exist_ok=True)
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

        if _adopt_legacy(item):
            done.append((name, "linked", _relocate(item)))
            continue

        if not has_weights_in_place(item):
            try:
                where = item.where()
                if where.is_symlink():
                    # Download into a real directory, not through a link
                    # that may dangle; _relocate moves it into the cache.
                    where.unlink()
                    where.mkdir()
                _drop_placeholders(where)
                item.warm()
                # AntiFold's download path puts a pathlib.Path on sys.path.
                # Weights are now fetched inside a tool call rather than in a
                # setup subprocess, and TensorFlow's import then dies on
                # `"site-packages" in p`. Hand later imports strings only.
                sys.path[:] = [str(p) for p in sys.path]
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
    out of site-packages while the cache still holds them.

    Weights that are nowhere on disk are downloaded here, on first use --
    setup no longer fetches them up front. The host is probed first, so a
    machine with no route to it (a compute node with no IPv4) is told in
    seconds instead of waiting out a connection timeout. Only what still
    cannot be had is reported back.
    """
    absent = []
    for name in names:
        item = MANAGED[name]
        if has_weights_in_place(item):
            if not is_linked(item):
                # A package fetched them by itself (LICHEN loading AbLang2,
                # TAP running ABodyBuilder2): move them into the cache before
                # a `uv sync` deletes them. Offline, and once.
                with abi_config.fetch_lock(name):
                    if has_weights_in_place(item) and not is_linked(item):
                        _relocate(item)
            continue
        if is_cached(item) or _adopt_legacy(item):
            _relocate(item)
            continue
        if (abi_config.auto_fetch_allowed()
                and abi_config.reachable(item.host, ipv4_only=item.needs_ipv4)):
            with abi_config.fetch_lock(name):
                if not is_cached(item):     # else another process just did it
                    print(f"AbI: downloading {item.what} on first use; "
                          f"it is cached, so this happens once.",
                          file=sys.stderr, flush=True)
                with abi_config.stdout_to_stderr():
                    [(_, outcome, _detail)] = fetch([name])
            if outcome != "failed":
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
    why = ("Automatic download is turned off ($ABI_NO_AUTO_FETCH or "
           "\"auto_fetch\": false in the config)."
           if not abi_config.auto_fetch_allowed() else
           "AbI tried to download them on first use and could not reach the "
           "host, or the download failed.")
    return {
        "success": False,
        "error": (
            why + "\n"
            "Model weights are not available:\n" + "\n".join(lines) +
            "\n\nFetch them with:\n"
            "  PYTHONPATH=$AbI_HOME $AbI_PYTHON -m abi_weights fetch\n"
            f"They are cached under {abi_config.cache_root()}, so this is a "
            "one-time download."
        ),
    }


def _print_status():
    print(f"cache: {abi_config.cache_root()}\n")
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
