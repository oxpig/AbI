"""Asset resolution for ABagent.

Model weights, container images and OAS datasets are too large to ship in the
repository, so every one of them is resolved at call time instead of being
hardcoded. This module is the only place that knows where they live.

Resolution order, first hit wins:

  1. the asset's environment variable   (e.g. $LICHEN_WEIGHTS)
  2. the config file                    ("assets" table, keyed by asset name)
  3. the cache directory                (~/.cache/abai/<relative path>)

Nothing resolves to a site-specific path. A machine with none of the three
raises MissingAsset, whose message names the asset, where to get it and which
environment variable would point at a copy already on disk.

Config file:  $ABAI_CONFIG, else $XDG_CONFIG_HOME/abai/config.json,
              else ~/.config/abai/config.json
Cache:        $ABAI_CACHE, else $XDG_CACHE_HOME/abai, else ~/.cache/abai

A site with shared mirrors (a cluster, a lab server) writes them once into the
config file and every tool picks them up:

    {"assets": {"kasearch_db": "/shared/datasets/kasearch/oasdb_small"}}
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional


class MissingAsset(Exception):
    """An asset could not be resolved. The message says how to supply it."""


class _Asset:
    __slots__ = ("name", "env", "cache", "kind", "what", "hint", "probe")

    def __init__(self, name, env, cache, kind, what, hint, probe=None):
        self.name = name        # key used by resolve() and in the config file
        self.env = env          # environment variable that overrides everything
        self.cache = cache      # path relative to the cache root
        self.kind = kind        # "file" or "dir"
        self.what = what        # human description, used in error messages
        self.hint = hint        # where to get it
        self.probe = probe      # for dirs: a file that must exist inside it


ASSETS = {
    "lichen_weights": _Asset(
        name="lichen_weights",
        env="LICHEN_WEIGHTS",
        cache="weights/lichen_model_weights.pt",
        kind="file",
        what="LICHEN model weights (98 MB)",
        hint=("download from Zenodo doi:10.5281/zenodo.15917096, or run "
              "`abai fetch weights`"),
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
        what="the SAbBox Singularity image (run_tap, run_humab)",
        hint=("this image is OPIG-internal; point $SABBOX_IMAGE at a copy, or "
              "use a build of ABagent where TAP runs natively"),
    ),
    "kasearch_db": _Asset(
        name="kasearch_db",
        env="KASEARCH_DB",
        cache="oas/small",
        kind="dir",
        what="a pre-aligned OAS database for KA-Search",
        hint=("run `abai fetch oas --tier small`, or download one directly. "
              "The tiers differ in coverage, not just size - tiny holds human "
              "heavy chains only, so species= is inert against it and "
              "chain='Light' fails. "
              "tiny 260MB "
              "https://zenodo.org/record/7562025/files/OAS-aligned-tiny.tar | "
              "small 2.8GB "
              "https://zenodo.org/record/7562025/files/OAS-aligned-small.tar | "
              "full 63GB http://opig.stats.ox.ac.uk/webapps/ngsdb/"
              "kasearch_aligned_oas/OAS-aligned-paper-version-20230111.tar"),
    ),
    "oas_unpaired": _Asset(
        name="oas_unpaired",
        env="OAS_UNPAIRED_PATH",
        cache="oas/unpaired",
        kind="dir",
        what="OAS per-study metadata CSVs",
        hint=("run `abai fetch oas --tier small`, or mirror "
              "http://opig.stats.ox.ac.uk/webapps/ngsdb/unpaired/. "
              "Passing local_oas_path=None queries the live OAS web service "
              "instead, at the cost of 404s on retired studies"),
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
    explicit = os.environ.get("ABAI_CACHE")
    if explicit:
        return Path(explicit).expanduser()
    configured = load_config().get("cache_root")
    if configured:
        return Path(configured).expanduser()
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg:
        return Path(xdg).expanduser() / "abai"
    return Path.home() / ".cache" / "abai"


def config_path() -> Path:
    """Location of the config file. It need not exist."""
    explicit = os.environ.get("ABAI_CONFIG")
    if explicit:
        return Path(explicit).expanduser()
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg).expanduser() / "abai" / "config.json"
    return Path.home() / ".config" / "abai" / "config.json"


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
            f"The ABagent config file at {path} could not be read: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise MissingAsset(
            f"The ABagent config file at {path} must hold a JSON object."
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

    yield cache_root() / asset.cache, "the ABagent cache"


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


if __name__ == "__main__":
    print(f"config: {config_path()}  (exists: {config_path().is_file()})")
    print(f"cache:  {cache_root()}")
    print()
    for name, info in status().items():
        mark = "OK     " if info["found"] else "MISSING"
        print(f"{mark} {name}: {info['found'] or info['what']}")
