"""Asset resolution for AbI.

Model weights, container images and OAS datasets are too large to ship in the
repository, so every one of them is resolved at call time instead of being
hardcoded. This module is the only place that knows where they live.

Resolution order, first hit wins:

  1. the asset's environment variable   (e.g. $LICHEN_WEIGHTS)
  2. the config file                    ("assets" table, keyed by asset name)
  3. the cache directory                (~/.cache/abi/<relative path>)

Nothing resolves to a site-specific path. A machine with none of the three
raises MissingAsset, whose message names the asset, where to get it and which
environment variable would point at a copy already on disk.

Config file:  $ABI_CONFIG, else $XDG_CONFIG_HOME/abi/config.json,
              else ~/.config/abi/config.json
Cache:        $ABI_CACHE, else $XDG_CACHE_HOME/abi, else ~/.cache/abi

A site with shared mirrors (a cluster, a lab server) writes them once into the
config file and every tool picks them up:

    {"assets": {"kasearch_db": "/shared/datasets/kasearch/oasdb_small"}}
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional


class MissingAsset(Exception):
    """An asset could not be resolved. The message says how to supply it."""


class _Asset:
    __slots__ = ("name", "env", "cache", "kind", "what", "hint", "probe",
                 "sources", "optional")

    def __init__(self, name, env, cache, kind, what, hint, probe=None,
                 sources=None, optional=False):
        self.name = name        # key used by resolve() and in the config file
        self.env = env          # environment variable that overrides everything
        self.cache = cache      # path relative to the cache root
        self.kind = kind        # "file" or "dir"
        self.what = what        # human description, used in error messages
        self.hint = hint        # where to get it
        self.probe = probe      # for dirs: a file that must exist inside it
        self.sources = sources or {}   # tier -> _Source, for fetchable assets
        self.optional = optional       # tools work without it, less well


class _Source:
    """One downloadable form of an asset."""
    __slots__ = ("url", "md5", "archive", "member", "size", "what")

    def __init__(self, url, md5=None, archive=None, member=None, size=None,
                 what=""):
        self.url = url
        self.md5 = md5          # verified after download when known
        self.archive = archive  # None | "zip" | "tar"
        self.member = member    # path inside the archive to keep
        self.size = size        # approximate bytes, for the user
        self.what = what


ASSETS = {
    "lichen_weights": _Asset(
        name="lichen_weights",
        env="LICHEN_WEIGHTS",
        cache="weights/lichen_model_weights.pt",
        kind="file",
        what="LICHEN model weights (98 MB)",
        hint="run `python -m abi_config fetch lichen_weights`",
        sources={"default": _Source(
            url="https://zenodo.org/api/records/15917096/files/Model.zip/content",
            md5="44b58244a4563cbc7b7b0fee1d0480a9",
            archive="zip",
            member="Model/model_weights.pt",
            size=94_236_081,
            what="Zenodo doi:10.5281/zenodo.15917096",
        )},
    ),
    "humab_models": _Asset(
        name="humab_models",
        env="HUMAB_MODELS",
        cache="weights/humab",
        kind="dir",
        what="Hu-mAb Random-Forest models (4.5 GB)",
        hint=("these are not publicly distributed yet and are available only "
              "inside OPIG; point $HUMAB_MODELS at a directory holding "
              "hv1-7.pkl, kv1-6.pkl, lv1-10.pkl and "
              "kappa_lambda_classifier_100.pkl"),
        probe="hv1.pkl",
    ),
    "sabbox_image": _Asset(
        name="sabbox_image",
        env="SABBOX_IMAGE",
        cache="images/sabbox.sif",
        kind="file",
        what="the SAbBox Singularity image (run_humab)",
        hint=("this image is OPIG-internal; point $SABBOX_IMAGE at a copy, or "
              "use a build of AbI where TAP runs natively"),
    ),
    "kasearch_db": _Asset(
        name="kasearch_db",
        env="KASEARCH_DB",
        cache="oas/db",
        kind="dir",
        what="a pre-aligned OAS database for KA-Search",
        hint=("run `python -m abi_config fetch kasearch_db --tier small`. "
              "The tiers differ in coverage, not just size - tiny holds human "
              "heavy chains only, so species= is inert against it and "
              "chain='Light' fails outright."),
        sources={
            "tiny": _Source(
                url="https://zenodo.org/record/7562025/files/OAS-aligned-tiny.tar",
                archive="tar", size=260_000_000,
                what="10M sequences, human heavy chains only"),
            "small": _Source(
                url="https://zenodo.org/record/7562025/files/OAS-aligned-small.tar",
                archive="tar", size=2_800_000_000,
                what="86M sequences, the usable default"),
            "full": _Source(
                url=("https://opig.stats.ox.ac.uk/webapps/ngsdb/kasearch_aligned_oas/"
                     "OAS-aligned-paper-version-20230111.tar"),
                archive="tar", size=63_000_000_000,
                what="2.4B sequences; needs IPv4 egress"),
        },
    ),
    "oas_unpaired": _Asset(
        name="oas_unpaired",
        env="OAS_UNPAIRED_PATH",
        cache="oas/unpaired",
        kind="dir",
        what="OAS per-study metadata CSVs (optional)",
        hint=("optional: mirror https://opig.stats.ox.ac.uk/webapps/ngsdb/unpaired/ "
              "and point $OAS_UNPAIRED_PATH at it. Without it KA-Search queries "
              "the live OAS web service, which works but returns 404s for "
              "studies that have since been retired"),
        optional=True,
    ),
}


# ---------------------------------------------------------------------------
# Roots
# ---------------------------------------------------------------------------

def cache_root() -> Path:
    """Directory holding downloaded assets.

    On a cluster this must be on shared storage: compute nodes have to see
    what was downloaded on a login node. $XDG_CACHE_HOME often points at
    node-local scratch (/var/tmp), which would be invisible from the job, so
    the config file can override it with "cache_root".
    """
    explicit = os.environ.get("ABI_CACHE")
    if explicit:
        return Path(explicit).expanduser()
    configured = load_config().get("cache_root")
    if configured:
        return Path(configured).expanduser()
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg:
        return Path(xdg).expanduser() / "abi"
    return Path.home() / ".cache" / "abi"


def config_path() -> Path:
    """Location of the config file. It need not exist."""
    explicit = os.environ.get("ABI_CONFIG")
    if explicit:
        return Path(explicit).expanduser()
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg).expanduser() / "abi" / "config.json"
    return Path.home() / ".config" / "abi" / "config.json"


def load_config() -> dict:
    """Parse the config file. A missing file is not an error; a broken one is."""
    path = config_path()
    if not path.is_file():
        return {}
    try:
        with open(path, "r") as handle:
            data = json.load(handle)
    except (json.JSONDecodeError, OSError) as exc:
        raise MissingAsset(
            f"The AbI config file at {path} could not be read: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise MissingAsset(
            f"The AbI config file at {path} must hold a JSON object."
        )
    return data


# ---------------------------------------------------------------------------
# Resolution
# ---------------------------------------------------------------------------

def _usable(asset: _Asset, path: Path) -> bool:
    if asset.kind == "dir":
        if not path.is_dir():
            return False
        if asset.probe and not (path / asset.probe).exists():
            return False
        return True
    return path.is_file()


def _candidates(asset: _Asset):
    """Every place the asset might be, in resolution order, with its source."""
    from_env = os.environ.get(asset.env)
    if from_env:
        yield Path(from_env).expanduser(), f"${asset.env}"

    configured = load_config().get("assets", {}).get(asset.name)
    if configured:
        yield Path(configured).expanduser(), str(config_path())

    yield cache_root() / asset.cache, "the AbI cache"


def locate(name: str) -> Optional[str]:
    """Return the asset's path, or None when it is not on this machine."""
    asset = ASSETS[name]
    for path, _source in _candidates(asset):
        if _usable(asset, path):
            return str(path)
    return None


def require(name: str) -> str:
    """Return the asset's path, or raise MissingAsset explaining how to get it."""
    found = locate(name)
    if found is not None:
        return found
    raise MissingAsset(describe_missing(name))


def describe_missing(name: str) -> str:
    """The message shown when an asset cannot be found anywhere."""
    asset = ASSETS[name]
    looked = []
    for path, source in _candidates(asset):
        looked.append(f"  {path}  ({source})")
    if asset.kind == "dir" and asset.probe:
        looked.append(f"  ...a directory counts only if it holds {asset.probe}")
    return (
        f"Could not find {asset.what}.\n"
        f"Looked in:\n" + "\n".join(looked) + "\n"
        f"To supply it: {asset.hint}\n"
        f"Already have a copy? Set ${asset.env} to its path, or add "
        f'"{asset.name}" to the "assets" table in {config_path()}.'
    )


def missing_asset_result(exc: MissingAsset) -> dict:
    """Shape a MissingAsset as the {'success': False, ...} dict tools return."""
    return {"success": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# Downloading on first use
# ---------------------------------------------------------------------------
#
# Setup no longer downloads model weights up front: they are 1.5 GB, and most
# sessions use one or two of the tools that need them. A tool that finds its
# weights missing fetches them on its first call instead -- but only after a
# short probe of the host, so a compute node with no route out fails in
# seconds, not after a multi-minute connection timeout inside a queued job.

def auto_fetch_allowed() -> bool:
    """False when $ABI_NO_AUTO_FETCH is set or the config says "auto_fetch": false."""
    if os.environ.get("ABI_NO_AUTO_FETCH", "").strip() not in ("", "0"):
        return False
    try:
        return load_config().get("auto_fetch", True) is not False
    except MissingAsset:
        return False


def reachable(host: str, ipv4_only: bool = False, timeout: float = 5.0) -> bool:
    """True when a TCP connection to host:443 opens within `timeout` seconds."""
    import socket
    family = socket.AF_INET if ipv4_only else socket.AF_UNSPEC
    try:
        infos = socket.getaddrinfo(host, 443, family, socket.SOCK_STREAM)
    except OSError:
        return False
    for fam, kind, proto, _name, addr in infos:
        try:
            with socket.socket(fam, kind, proto) as sock:
                sock.settimeout(timeout)
                sock.connect(addr)
                return True
        except OSError:
            continue
    return False


class stdout_to_stderr:
    """Point file descriptor 1 at stderr for the duration, at the OS level.

    A first-use download now runs inside a tool call, and under the MCP
    server stdout carries protocol messages only. contextlib.redirect_stdout
    catches Python prints but not child processes: AbLang and AbLang2 unpack
    their weights with `tar -zxvf`, whose file listing went straight to the
    protocol stream and broke the session. dup2 covers both.
    """

    def __enter__(self):
        sys.stdout.flush()
        try:
            self.saved = os.dup(1)
            os.dup2(2, 1)
        except OSError:
            self.saved = None
        return self

    def __exit__(self, *exc):
        sys.stdout.flush()
        if self.saved is not None:
            os.dup2(self.saved, 1)
            os.close(self.saved)
        return False


class fetch_lock:
    """Serialise downloads of one asset across processes.

    Two tools called at once would otherwise both download the same weights
    and race to move them into the cache. A no-op where fcntl is missing.
    """

    def __init__(self, name: str):
        self.path = cache_root() / "locks" / f"{name}.lock"
        self.handle = None

    def __enter__(self):
        try:
            import fcntl
        except ImportError:
            return self
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = open(self.path, "w")
        fcntl.flock(self.handle, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        if self.handle is not None:
            self.handle.close()     # closing releases the lock
        return False


def ensure(name: str) -> str:
    """Like require(), but download a fetchable asset on first use.

    Only assets with a single default source qualify (the LICHEN weights);
    the OAS database comes in tiers whose choice is the user's, and is never
    fetched implicitly.
    """
    found = locate(name)
    if found is not None:
        return found
    asset = ASSETS[name]
    source = asset.sources.get("default")
    if source is None or len(asset.sources) != 1 or not auto_fetch_allowed():
        raise MissingAsset(describe_missing(name))
    from urllib.parse import urlparse
    if not reachable(urlparse(source.url).hostname):
        raise MissingAsset(
            describe_missing(name) +
            f"\n(Tried to download it automatically, but "
            f"{urlparse(source.url).hostname} is not reachable from here.)")
    with fetch_lock(name):
        found = locate(name)            # another process may have finished it
        if found is not None:
            return found
        with stdout_to_stderr():
            fetch(name)
    return require(name)


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------

def _human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024


def _download(url: str, dest: Path, md5: str = None, expected: int = None):
    """Download with resume and verification. Leaves dest complete or absent."""
    import hashlib
    import urllib.request

    part = dest.with_suffix(dest.suffix + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    have = part.stat().st_size if part.exists() else 0

    request = urllib.request.Request(url)
    if have:
        request.add_header("Range", f"bytes={have}-")
        print(f"  resuming at {_human(have)}")

    with urllib.request.urlopen(request, timeout=60) as response:
        # A server that ignores Range restarts the file; do not append to it.
        status_code = getattr(response, "status", None) or response.getcode()
        if have and status_code != 206:
            have = 0
            part.unlink(missing_ok=True)
        total = int(response.headers.get("Content-Length", 0)) + have
        if not total and expected:
            total = expected

        with open(part, "ab" if have else "wb") as handle:
            done, step = have, 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
                done += len(chunk)
                if total and done * 20 // total > step:
                    step = done * 20 // total
                    print(f"  {_human(done)} / {_human(total)}  ({done * 100 // total}%)",
                          flush=True)

    if md5:
        digest = hashlib.md5()
        with open(part, "rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != md5:
            part.unlink(missing_ok=True)
            raise MissingAsset(
                f"Checksum mismatch for {url}\n"
                f"  expected md5 {md5}\n  got      md5 {digest.hexdigest()}\n"
                "The download was discarded; try again."
            )
        print(f"  md5 ok ({md5})")

    part.replace(dest)


def _unpack(archive_path: Path, kind: str, into: Path):
    import tarfile
    import zipfile

    into.mkdir(parents=True, exist_ok=True)
    if kind == "zip":
        with zipfile.ZipFile(archive_path) as zf:
            zf.extractall(into)
    elif kind == "tar":
        with tarfile.open(archive_path) as tf:
            # filter="data" refuses absolute paths, .. traversal and special
            # files. Python 3.14 makes it the default; be explicit until then.
            try:
                tf.extractall(into, filter="data")
            except TypeError:
                tf.extractall(into)
    else:
        raise MissingAsset(f"unknown archive kind {kind!r}")


def fetch(name: str, tier: str = None, force: bool = False) -> str:
    """Download an asset into the cache. Returns where it landed."""
    import shutil
    import tempfile

    asset = ASSETS[name]
    if not asset.sources:
        raise MissingAsset(
            f"{asset.what} cannot be downloaded automatically.\n{asset.hint}"
        )

    tier = tier or ("default" if "default" in asset.sources else "small")
    if tier not in asset.sources:
        raise MissingAsset(
            f"{name} has no tier {tier!r}; choose from "
            f"{', '.join(asset.sources)}"
        )
    source = asset.sources[tier]

    target = cache_root() / asset.cache
    (cache_root() / "tmp").mkdir(parents=True, exist_ok=True)
    if not force and _usable(asset, target):
        return f"{target} (already present; pass force=True to replace)"

    print(f"{name}: {source.what or source.url}")
    if source.size:
        print(f"  about {_human(source.size)}")

    with tempfile.TemporaryDirectory(dir=str(cache_root() / "tmp"),
                                     prefix=f"{name}-") as workdir:
        work = Path(workdir)
        downloaded = work / Path(source.url.split("?")[0]).name
        _download(source.url, downloaded, md5=source.md5, expected=source.size)

        if source.archive:
            print("  unpacking")
            unpacked = work / "unpacked"
            _unpack(downloaded, source.archive, unpacked)
            if source.member:
                staged = unpacked / source.member
            else:
                # A tarball of one directory becomes that directory.
                entries = list(unpacked.iterdir())
                staged = entries[0] if len(entries) == 1 and entries[0].is_dir() \
                    else unpacked
        else:
            staged = downloaded

        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target) if target.is_dir() else target.unlink()
        shutil.move(str(staged), str(target))

    if asset.kind == "dir" and tier != "default":
        (target / "TIER").write_text(tier + "\n")
    print(f"  -> {target}")
    return str(target)


def status() -> dict:
    """Which assets are present, for setup and diagnostics."""
    report = {}
    for name, asset in ASSETS.items():
        found = locate(name)
        report[name] = {
            "what": asset.what,
            "found": found,
            "env": asset.env,
            "cache": str(cache_root() / asset.cache),
        }
    return report


def _print_status(show_all=False):
    print(f"config: {config_path()}  (exists: {config_path().is_file()})")
    print(f"cache:  {cache_root()}")
    print()
    for name, info in status().items():
        asset = ASSETS[name]
        # An asset with no sources cannot be fetched: it is OPIG-internal and
        # nobody outside the group can obtain it. Listing it as MISSING makes a
        # healthy install read as half-broken, and there is nothing to act on,
        # so it is shown only when it is actually there -- or under --all.
        if not info["found"] and not asset.sources and not show_all:
            continue
        if info["found"]:
            mark = "OK      "
        elif asset.optional:
            mark = "OPTIONAL"
        elif asset.sources:
            mark = "FETCHABLE"
        else:
            mark = "MISSING "
        print(f"{mark} {name}: {info['found'] or asset.what}")
        if not info["found"] and asset.sources:
            tiers = ", ".join(asset.sources)
            print(f"         python -m abi_config fetch {name}"
                  + (f" --tier <{tiers}>" if tiers != "default" else ""))


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="AbI asset resolution")
    parser.add_argument("action", choices=["status", "fetch"], nargs="?",
                        default="status")
    parser.add_argument("names", nargs="*",
                        help="assets to fetch (default: everything fetchable)")
    parser.add_argument("--tier", help="which tier to fetch, where it applies")
    parser.add_argument("--force", action="store_true",
                        help="re-download even if already present")
    parser.add_argument("--all", action="store_true",
                        help="also list assets that cannot be fetched "
                             "outside OPIG")
    args = parser.parse_args(argv)

    if args.action == "status":
        _print_status(show_all=args.all)
        return 0

    names = args.names or [n for n, a in ASSETS.items()
                           if a.sources and not a.optional]
    unknown = [n for n in names if n not in ASSETS]
    if unknown:
        parser.error(f"unknown asset(s): {', '.join(unknown)}")

    (cache_root() / "tmp").mkdir(parents=True, exist_ok=True)
    failed = []
    for name in names:
        try:
            fetch(name, tier=args.tier, force=args.force)
        except Exception as exc:
            failed.append(name)
            print(f"FAILED {name}: {exc}\n")
    print()
    _print_status()
    return 1 if failed else 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
