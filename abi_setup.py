"""One-command setup for AbI.

Detects the machine, installs the right environment, fetches every asset that
can be fetched, verifies the result by running real tools, and prints what
this machine can and cannot do.

    python3 abi_setup.py              detect, install, verify (a few minutes)
    python3 abi_setup.py --fetch-weights   also download all model weights now
    python3 abi_setup.py --check      report only; change nothing
    python3 abi_setup.py --extra cpu  force the CPU environment
    python3 abi_setup.py --oas-tier small

Runs on any Python 3.8+, including before the project environment exists:
it shells out to `uv` and then to the environment uv builds. Nothing here
imports the project's dependencies.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent

# Where the environment is built. It defaults to .venv beside the code, but
# must be settable: installed as a Claude Code plugin, the code lives in a
# cache directory that is REPLACED on every plugin update, so an environment
# built there would be orphaned the first time the plugin updates. The command
# passes ${CLAUDE_PLUGIN_DATA}, which survives updates.
VENV = Path(os.environ.get("ABI_VENV") or (HOME / ".venv"))
VENV_PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _set_env_dir(path):
    global VENV, VENV_PY
    VENV = Path(path).expanduser().resolve()
    VENV_PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

# ---------------------------------------------------------------------------
# Locations: where the environment and the downloads go
# ---------------------------------------------------------------------------
#
# Both are asked once, on the first install, and recorded in config.json
# ("env_dirs", per install, and "cache_root"). Every later run -- a re-run, a plugin update --
# reuses them without asking, because asking again would invite a second
# multi-GB environment nobody needs.

INSTALL_KEY = "default"            # set in main(), see install_key()
ENV_GB = {"cpu": 4, "gpu": 7}      # what a built environment takes
CACHE_GB = 1.5                     # model weights; the OAS database is extra
OAS_GB = {"none": 0, "tiny": 0.3, "small": 2.8, "full": 63}


def read_config() -> dict:
    """config.json as a dict; {} when it is missing or unreadable."""
    import abi_config
    try:
        return abi_config.load_config()
    except Exception:
        return {}


def default_cache_root() -> Path:
    # Not $XDG_CACHE_HOME: on a cluster it often points at node-local
    # scratch, which a compute node cannot see.
    return Path.home() / ".cache" / "abi"


def _ceph_quota_free(probe: Path):
    """Bytes left under the nearest CephFS quota above `probe`, or None.

    CephFS enforces quotas per directory and reports them only through
    extended attributes: statvfs, and so disk_usage, shows the whole
    cluster's free space (petabytes) even when the home directory is full.
    """
    if not hasattr(os, "getxattr"):
        return None                    # macOS, Windows: no CephFS here
    for directory in [probe, *probe.parents]:
        try:
            limit = int(os.getxattr(directory, "ceph.quota.max_bytes"))
        except (OSError, ValueError):
            continue
        if limit <= 0:
            continue                   # 0 means no quota on this directory
        try:
            used = int(os.getxattr(directory, "ceph.dir.rbytes"))
        except (OSError, ValueError):
            return None
        return max(limit - used, 0)
    return None


def space(path):
    """(free GB, what limits it) for the place that would hold `path`.

    What limits it is "quota" when a CephFS quota is tighter than the
    filesystem, else "disk". Other quota systems (NFS, Lustre) are not
    visible here, so the "disk" figure can still be optimistic on them.
    """
    probe = Path(path).expanduser()
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    try:
        free = shutil.disk_usage(probe).free
    except OSError:
        return None, None
    limited_by = "disk"
    quota_free = _ceph_quota_free(probe)
    if quota_free is not None and quota_free < free:
        free, limited_by = quota_free, "quota"
    return round(free / 1e9, 1), limited_by


def free_gb(path):
    return space(path)[0]


def scratch_suggestions() -> list:
    """Large shared storage the site advertises, if any."""
    seen = []
    for var in ("SCRATCH", "WORK", "PROJECT", "DATA"):
        value = os.environ.get(var)
        if value and Path(value).is_dir() and value not in seen:
            seen.append(value)
    return seen


def install_key(args) -> str:
    """Which install a recorded environment belongs to.

    The plugin and a clone are separate installs that can live side by side,
    and must not adopt each other's environment: the plugin passes
    --default-env-dir, a clone does not and is keyed by its own folder.
    """
    return "plugin" if args.default_env_dir else str(HOME)


def recorded_env(config, args):
    return (config.get("env_dirs") or {}).get(install_key(args))


def resolve_locations(args) -> dict:
    """Decide where the environment and the cache go, and whether to ask.

    Precedence for each: what this run was told (--env-dir, --cache-dir,
    $ABI_VENV, $ABI_CACHE), then what an earlier run recorded, then the
    default. Only a first install, with nothing chosen and nothing built,
    is asked.
    """
    config = read_config()

    if args.env_dir or os.environ.get("ABI_VENV"):
        env, env_from = Path(args.env_dir or os.environ["ABI_VENV"]), "given"
    elif recorded_env(config, args):
        env, env_from = Path(recorded_env(config, args)), "recorded"
    else:
        env = Path(args.default_env_dir) if args.default_env_dir else HOME / ".venv"
        env_from = "default"
    env = env.expanduser().resolve()
    env_built = (env / "pyvenv.cfg").is_file()

    if args.cache_dir or os.environ.get("ABI_CACHE"):
        cache, cache_from = Path(args.cache_dir or os.environ["ABI_CACHE"]), "given"
    elif config.get("cache_root"):
        cache, cache_from = Path(config["cache_root"]), "recorded"
    else:
        cache, cache_from = default_cache_root(), "default"
    cache = cache.expanduser().resolve()

    previous_env = recorded_env(config, args)
    previous_cache = config.get("cache_root")
    return {
        "env": {
            "path": str(env), "from": env_from, "built": env_built,
            "ask": env_from == "default" and not env_built,
            "previous": previous_env if previous_env and
                        Path(previous_env).expanduser().resolve() != env else None,
        },
        "cache": {
            "path": str(cache), "from": cache_from,
            "ask": cache_from == "default",
            "previous": previous_cache if previous_cache and
                        Path(previous_cache).expanduser().resolve() != cache else None,
        },
    }


def plan(args, found) -> dict:
    """What setup would do with the locations, for /abi:setup to show."""
    where = resolve_locations(args)
    extra = choose_extra(found, args.extra)
    env_need = ENV_GB[extra]
    cache_need = CACHE_GB + OAS_GB[args.oas_tier]
    for key, need in (("env", env_need), ("cache", cache_need)):
        free, limited_by = space(where[key]["path"])
        where[key].update(needs_gb=need, free_gb=free, limited_by=limited_by)
    for key in ("env", "cache"):
        item = where[key]
        item["enough_space"] = (item["free_gb"] is None
                                or item["free_gb"] >= item["needs_gb"] * 1.2)
    where["extra"] = extra
    where["suggestions"] = scratch_suggestions()
    where["note"] = ("free_gb accounts for a CephFS quota when there is "
                     "one (limited_by: quota). Other quota systems are not "
                     "visible, so with limited_by: disk a cluster home "
                     "directory may still have less room than shown. On a "
                     "cluster both places must be visible from the compute "
                     "nodes.")
    return where


def ask_in_terminal(where):
    """Run from a terminal: ask, offering the default. Otherwise do nothing."""
    if not sys.stdin.isatty():
        return
    labels = {"env": "install its software", "cache": "keep the AI models it downloads"}
    for key in ("env", "cache"):
        item = where[key]
        if not item["ask"]:
            continue
        free = item.get("free_gb")
        left = ""
        if free is not None:
            left = (f", {free} GB left in your quota there"
                    if item.get("limited_by") == "quota"
                    else f", {free} GB free there")
        say(f"Where should AbI {labels[key]} (about {item['needs_gb']} GB{left})?")
        if free is not None and free < item["needs_gb"] * 1.2:
            say("  That is not enough room: type a place with more space.")
        answer = input(f"  [{item['path']}] ").strip()
        if answer:
            item["path"] = str(Path(answer).expanduser().resolve())
            item["from"] = "given"


def move_cache(old: Path, new: Path):
    """Move what an earlier cache holds into the newly chosen one.

    The package locations link into the cache, so after a move those links
    point at nothing; `abi_weights relink` (or the next tool call) points
    them at the new copy.
    """
    if not old.is_dir() or old.resolve() == new.resolve():
        return
    new.mkdir(parents=True, exist_ok=True)
    moved = []
    for entry in old.iterdir():
        if entry.name == "locks":
            continue
        target = new / entry.name
        if target.exists():
            continue                      # never overwrite the new cache
        shutil.move(str(entry), str(target))
        moved.append(entry.name)
    if moved:
        say(f"  moved {', '.join(sorted(moved))} from {old} to {new}")


def say(message=""):
    print(message, flush=True)


def head(title):
    say()
    say(title)
    say("-" * len(title))


def run(cmd, **kwargs):
    """Run a command, streaming its output. Returns the CompletedProcess."""
    return subprocess.run(cmd, cwd=str(HOME), **kwargs)


def capture(cmd, timeout=60):
    """Run a command and return (ok, stdout). Never raises."""
    try:
        done = subprocess.run(cmd, cwd=str(HOME), capture_output=True,
                              text=True, timeout=timeout)
        return done.returncode == 0, done.stdout.strip()
    except Exception:
        return False, ""


# ---------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------

def adopt_recorded_env():
    """Point at an environment a previous setup recorded, if this path has none.

    A plugin install builds into the plugin's data directory, but someone who
    already ran setup from a checkout has a working environment somewhere else
    and `config.json` records its interpreter. Without this, `--check` reports
    that nothing is built while the skills -- which source `env.sh` -- happily
    use that very interpreter, so the two halves of the same plugin disagree
    and the user is told to build a second multi-GB environment they do not
    need.

    The recorded path is only adopted when the interpreter is actually there,
    so a deleted checkout falls through to the honest "not built yet".
    """
    if VENV_PY.exists():
        return None
    path = Path.home() / ".config" / "abi" / "config.json"
    try:
        recorded = json.loads(path.read_text()).get("python")
    except (OSError, ValueError):
        return None
    if not recorded or not Path(recorded).exists():
        return None
    # Not resolve(): a venv's bin/python is a symlink to the interpreter uv
    # manages, and following it lands outside the environment entirely.
    _set_env_dir(Path(recorded).parent.parent)
    return VENV if VENV_PY.exists() else None


def detect():
    found = {
        "os": platform.system(),
        "arch": platform.machine(),
        "python": platform.python_version(),
        "uv": shutil.which("uv"),
        "docker": shutil.which("docker"),
        "apptainer": shutil.which("apptainer") or shutil.which("singularity"),
        "venv": VENV_PY.exists(),
    }

    ok, out = capture(["nvidia-smi", "--query-gpu=name,memory.total",
                       "--format=csv,noheader"], timeout=20)
    found["gpu"] = out.splitlines()[0].strip() if ok and out else None

    # A Mac never gets CUDA, whatever else is installed.
    if found["os"] == "Darwin":
        found["gpu"] = None
    return found


def report_detection(found):
    head("This machine")
    say(f"  os/arch     {found['os']} {found['arch']}")
    say(f"  python      {found['python']}")
    say(f"  uv          {found['uv'] or 'not installed'}")
    say(f"  gpu         {found['gpu'] or 'none detected'}")
    containers = [n for n in ("docker", "apptainer") if found[n]]
    say(f"  containers  {', '.join(containers) if containers else 'none'}")
    say(f"  environment {VENV if found['venv'] else 'not built yet'}")


def choose_extra(found, forced=None):
    if forced:
        return forced
    return "gpu" if found["gpu"] else "cpu"


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------

def macos_ready() -> bool:
    """On a Mac, check the two things the install cannot do without.

    freesasa ships no macOS wheel, so it is compiled, which needs Apple's
    command line tools (they also provide git, which the install uses).
    openbabel-wheel's and hmmer's macOS wheels need macOS 14 or later. Say so before a
    long install fails halfway through.
    """
    if platform.system() != "Darwin":
        return True
    ok = True
    release = platform.mac_ver()[0] or "0"
    if int(release.split(".")[0]) < 14:
        say(f"  AbI needs macOS 14 (Sonoma) or later; this Mac runs {release}.")
        ok = False
    tools = subprocess.run(["xcode-select", "-p"], capture_output=True)
    if tools.returncode != 0:
        say("  AbI compiles one package, which needs Apple's command line tools.")
        say("  Install them, then run setup again:")
        say("      xcode-select --install")
        ok = False
    return ok


def ensure_uv(found):
    if found["uv"]:
        return True
    head("Installing uv")
    say("  uv is the package manager AbI installs with.")
    done = run([sys.executable, "-m", "pip", "install", "--user", "--quiet", "uv"])
    uv = installed_uv() if done.returncode == 0 else None
    if not uv:
        say("  Could not install uv automatically. Install it yourself with:")
        say("    curl -LsSf https://astral.sh/uv/install.sh | sh")
        if platform.system() == "Darwin":
            say("  or, with Homebrew:  brew install uv")
        return False
    found["uv"] = uv
    say(f"  installed: {found['uv']}")
    return True


def installed_uv():
    """Where `pip install --user uv` put the binary.

    Not always ~/.local/bin: on macOS a user install goes to
    ~/Library/Python/3.X/bin, which is not on PATH either. The uv package
    knows its own binary, so ask it.
    """
    done = subprocess.run(
        [sys.executable, "-c", "import uv; print(uv.find_uv_bin())"],
        capture_output=True, text=True)
    candidates = [done.stdout.strip()] if done.returncode == 0 else []
    import sysconfig
    scheme = "osx_framework_user" if sys.platform == "darwin" else f"{os.name}_user"
    try:
        scripts = sysconfig.get_path("scripts", scheme)
    except KeyError:
        scripts = sysconfig.get_path("scripts", f"{os.name}_user")
    candidates += [shutil.which("uv"),
                   os.path.join(scripts, "uv"),
                   str(Path.home() / ".local/bin/uv")]
    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


#   {'Threads', str(n_threads)}   a set
#   {'Threads': str(n_threads)}   what OpenMM wants
IMMUNEBUILDER_THREADS_BUG = ("{'Threads', str(n_threads)}",
                             "{'Threads': str(n_threads)}")


def _immunebuilder_refine_py():
    hits = sorted(VENV.glob("lib/python3*/site-packages/ImmuneBuilder/refine.py"))
    return hits[0] if hits else None


def immunebuilder_threads_bug_present():
    path = _immunebuilder_refine_py()
    return bool(path) and IMMUNEBUILDER_THREADS_BUG[0] in path.read_text()


def patch_immunebuilder_threads(quiet=False):
    """Fix ImmuneBuilder 1.2's set-instead-of-dict in refine.py.

    `strained_sidechain_bonds_fixer` builds OpenMM's platform properties as
    `{'Threads', str(n_threads)}` -- a set, not a dict. Line 158 of the same
    file gets it right; line 346 has a comma where it needs a colon. OpenMM
    wants a string map, so the Context constructor raises TypeError and the
    ABodyBuilder2 CLI exits non-zero.

    It only bites when n_threads > 0 AND the model has strained side-chain
    bonds, which is why most antibodies are unaffected: our own
    predict_structure leaves n_threads at -1 and never enters that branch,
    but TAP shells out to `ABodyBuilder2 --n_threads 1` and so dies on any
    antibody that needs the fixer -- reporting "unable to generate a model"
    for a perfectly ordinary Fv. Present in ImmuneBuilder 1.2, the current
    release.

    `uv sync` restores the original file, so this runs after every sync.
    Returns True if it patched, False if already correct, None if not found.
    """
    bad, good = IMMUNEBUILDER_THREADS_BUG
    path = _immunebuilder_refine_py()
    if path is None:
        return None
    src = path.read_text()
    if bad not in src:
        return False
    path.write_text(src.replace(bad, good))
    if not quiet:
        say("  patched ImmuneBuilder's refine.py for an upstream n_threads bug")
        say("  (without it, TAP reports no model for some ordinary antibodies)")
    return True


# Package directories abi_weights replaces with links into the cache, and whose
# zero-byte placeholders it deletes. Missing files there are expected, and a
# reinstall would write placeholders through the link over the real weights.
WEIGHT_DIRS = ("ImmuneBuilder/trained_model/", "ablang/model-weights-",
               "ablang2/model-weights-", "models/")


def damaged_packages():
    """Installed packages with files missing from disk, by their RECORD.

    Two distributions that install into one directory break each other when
    one is removed. tensorflow and tensorflow-cpu both own tensorflow/, and
    0.8.29 and earlier installed both on the CPU extra; 0.8.30 drops
    tensorflow, and uninstalling it deleted 12,000 of tensorflow-cpu's files.
    Checking every RECORD costs well under a second and catches any such
    collision, not just this one.
    """
    import csv
    damaged = []
    for site in VENV.glob("lib/python3*/site-packages"):
        for record in site.glob("*.dist-info/RECORD"):
            try:
                with open(record, newline="") as handle:
                    paths = [row[0] for row in csv.reader(handle) if row]
            except OSError:
                continue
            missing = [p for p in paths
                       if "__pycache__" not in p
                       and not p.startswith(WEIGHT_DIRS)
                       and not (site / p).exists()]
            if missing:
                meta = record.parent / "METADATA"
                name = record.parent.name.split("-")[0]
                try:
                    for line in meta.read_text(errors="replace").splitlines():
                        if line.startswith("Name:"):
                            name = line.split(":", 1)[1].strip()
                            break
                except OSError:
                    pass
                damaged.append(name)
    return sorted(set(damaged))


def sync_environment(found, extra):
    head(f"Building the {extra.upper()} environment")
    if extra == "cpu" and found["gpu"]:
        say("  (a GPU was detected, but --extra cpu was requested)")
    elif extra == "gpu" and not found["gpu"]:
        say("  WARNING: no GPU detected, but --extra gpu was requested.")
    say("  This downloads several GB the first time.")
    env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(VENV))
    # --locked: install exactly what uv.lock records. Without it a lockfile
    # that has drifted from pyproject.toml is silently re-resolved on the
    # user's machine, so two installs of one version can differ.
    done = run([found["uv"], "sync", "--locked", "--extra", extra], env=env)
    if done.returncode != 0:
        say("  uv sync failed. Nothing else can run until it succeeds.")
        return False
    damaged = damaged_packages()
    if damaged:
        say(f"  repairing packages with missing files: {', '.join(damaged)}")
        cmd = [found["uv"], "sync", "--locked", "--extra", extra]
        for name in damaged:
            cmd += ["--reinstall-package", name]
        if run(cmd, env=env).returncode != 0 or damaged_packages():
            say("  the repair did not complete; delete the environment and "
                "run setup again:")
            say(f"      rm -rf {VENV} && python3 abi_setup.py")
            return False
    say(f"  environment ready: {VENV}")
    patch_immunebuilder_threads()
    return True


def report_previous_env(where):
    """A new place was chosen: say the old environment is now unused."""
    old = where["env"].get("previous")
    if not old or not (Path(old) / "pyvenv.cfg").is_file():
        return
    ok, out = capture(["du", "-sh", old], timeout=120)
    size = out.split()[0] if ok and out else "several GB"
    say(f"  The environment at {old} ({size}) is no longer used.")
    say(f"  To free that space:  rm -rf {old}")


def ensure_config(chosen_cache=None):
    """Record where the code and the interpreter are, and write env.sh.

    Nothing else can work this out reliably. A session started in the user's
    own folder has no idea where AbI lives -- especially when it is
    installed as a plugin, where the code sits in a cache directory nobody
    would guess. This file is the only vantage point that always knows: it IS
    the code. So it writes both paths down, and every skill sources them.
    """
    ok, out = capture([str(VENV_PY), "-c",
                       "import abi_config as c; print(c.config_path())"])
    path = Path(out) if ok and out else (Path.home() / ".config/abi/config.json")
    path.parent.mkdir(parents=True, exist_ok=True)

    config = {}
    if path.exists():
        try:
            config = json.loads(path.read_text())
        except Exception:
            say(f"  could not parse {path}; leaving it alone")
            config = None

    if config is not None:
        config.setdefault("_comment",
                          "AbI paths for this machine. cache_root must be "
                          "on storage every node can see. Environment "
                          "variables win over anything here.")
        # $XDG_CACHE_HOME often points at node-local scratch on a cluster,
        # which a compute node cannot see.
        if chosen_cache is not None:
            previous = Path(config.get("cache_root") or default_cache_root())
            move_cache(previous.expanduser(), chosen_cache)
            config["cache_root"] = str(chosen_cache)
        config.setdefault("cache_root", str(default_cache_root()))
        config.setdefault("assets", {})
        config["home"] = str(HOME)          # always refreshed: it can move
        config["python"] = str(VENV_PY)
        # The choice, so it is not asked again; per install, see install_key.
        config.setdefault("env_dirs", {})[INSTALL_KEY] = str(VENV)
        path.write_text(json.dumps(config, indent=2) + "\n")
        say(f"  config: {path}")

    env_sh = path.parent / "env.sh"
    # AbI_HOME is recorded, not derived, because a session started in the
    # user's own folder cannot work it out. But a plugin install puts the code
    # in a version-numbered directory, and a plugin update moves it and cleans
    # the old one up -- so the recorded path can go stale overnight. Check it,
    # and recover from the plugin cache before giving up. The interpreter is
    # safe: it lives under CLAUDE_PLUGIN_DATA, which updates do not move.
    env_sh.write_text(
        "# Written by abi_setup.py. Sourced by AbI's skills so a session\n"
        "# started in any folder can find the code and the interpreter.\n"
        # Filled in only when unset, so a user who points AbI_PYTHON at an
        # environment of their own keeps it: sourcing this file must not
        # silently override the variable three other places say wins.
        f'export AbI_HOME="${{AbI_HOME:-{HOME}}}"\n'
        f'export AbI_PYTHON="${{AbI_PYTHON:-{VENV_PY}}}"\n'
        "\n"
        'if [ ! -f "$AbI_HOME/claude_agent.py" ]; then\n'
        "    # A plugin update replaced the version directory this pointed at.\n"
        '    _abi_found=$(ls -d "$HOME"/.claude/plugins/cache/*/abi/*/ 2>/dev/null \\\n'
        "        | sort -V | tail -1)\n"
        '    if [ -n "$_abi_found" ] && [ -f "$_abi_found/claude_agent.py" ]; then\n'
        '        export AbI_HOME="${_abi_found%/}"\n'
        "    else\n"
        '        echo "AbI: the code is not at $AbI_HOME any more." >&2\n'
        '        echo "AbI: run /abi:setup (or python3 abi_setup.py) again." >&2\n'
        "    fi\n"
        "    unset _abi_found\n"
        "fi\n"
    )
    say(f"  env:    {env_sh}")


def fetch_assets(oas_tier, weights_now):
    head("Model weights and data")
    if weights_now:
        say("  Packages that download their own weights put them inside the")
        say("  environment, where `uv sync` would delete them. These are moved")
        say("  into the cache and linked back, so a rebuild costs no download.")
        run([str(VENV_PY), "-m", "abi_weights", "fetch"])
        say()
        say("  Weights that are not bundled with any package:")
        run([str(VENV_PY), "-m", "abi_config", "fetch", "lichen_weights"])
    else:
        # 1.5 GB that most sessions only partly use. Each tool fetches its
        # own on its first call, into the same cache, so nothing is lost.
        say("  Model weights (about 1.5 GB) download on first use: each tool")
        say("  fetches its own the first time it runs, once. To fetch them all")
        say("  now -- on a cluster, do this on a login node -- run:")
        say("      python3 abi_setup.py --fetch-weights")
    if oas_tier != "none":
        run([str(VENV_PY), "-m", "abi_config", "fetch", "kasearch_db",
             "--tier", oas_tier])
    else:
        say("  (no OAS database: KA-Search is unavailable until you fetch")
        say("   one with `python -m abi_config fetch kasearch_db --tier")
        say("   small`, or point $KASEARCH_DB at an aligned OAS directory)")


SMOKE = r"""
import json, sys
results = {}

def check(name, fn):
    try:
        results[name] = (True, fn())
    except Exception as exc:
        results[name] = (False, f"{type(exc).__name__}: {exc}")

H = ("QVQLVQSGAEVKKPGASVKVSCKASGYTFTSYAMHWVRQAPGQRLEWMGWINAGNGNTKYSQKFQ"
     "GRVTITRDTSASTAYMELSSLRSEDTAVYYCARDRGYTWFDYWGQGTLVTVSS")
L = ("DIQMTQSPSSLSASVGDRVTITCRASQSISSYLNWYQQKPGKAPKLLIYAASSLQSGVPSRFSGS"
     "GSGTDFTLTISSLQPEDFATYYCQQSYSTPPTFGQGTKVEIK")

def ok(r, what):
    if not r.get("success"):
        raise RuntimeError(str(r.get("error"))[:200])
    return what

def numbering():
    from claude_agent import execute_anarci_number
    r = execute_anarci_number(H)
    return ok(r, f"chain {r.get('chain_type')}, species {r.get('species')}")

def liabilities():
    from claude_agent import execute_check_liabilities
    r = execute_check_liabilities(H)
    return ok(r, f"{len(r.get('liabilities', []))} motifs")

def torch_device():
    import torch
    return f"torch {torch.__version__}, cuda={torch.cuda.is_available()}"

def tf_device():
    import os
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    import tensorflow as tf
    return f"tensorflow {tf.__version__}, gpus={len(tf.config.list_physical_devices('GPU'))}"

def structure():
    from claude_agent import execute_predict_structure
    r = execute_predict_structure(heavy=H, light=L)
    return ok(r, "structure predicted")

def structure_or_skip():
    import abi_weights
    if "abodybuilder2" in abi_weights.missing():
        return "skipped: its weights download on first use"
    return structure()

FULL = sys.argv[1:] == ["full"]
check("numbering (ANARCI)", numbering)
check("liabilities", liabilities)
check("torch", torch_device)
if FULL:
    check("tensorflow", tf_device)
    check("structure prediction", structure_or_skip)
print("SMOKE" + json.dumps({k: list(v) for k, v in results.items()}))
"""


def smoke_test(full=False):
    """Run real tools. The quick form takes seconds; `full` adds TensorFlow
    and a structure prediction, about a minute more on a CPU."""
    head("Verifying the install")
    say("  Running real tools, not just imports.")
    # Verification must never be what downloads a gigabyte.
    env = dict(os.environ, ABI_NO_AUTO_FETCH="1")
    done = subprocess.run([str(VENV_PY), "-c", SMOKE] + (["full"] if full else []),
                          cwd=str(HOME), env=env,
                          capture_output=True, text=True, timeout=1800)
    results = {}
    for line in done.stdout.splitlines():
        if line.startswith("SMOKE"):
            results = json.loads(line[len("SMOKE"):])
    if not results:
        say("  Could not run the smoke test:")
        say("  " + (done.stderr.strip().splitlines() or ["no output"])[-1])
        return {}
    say()
    for name, (passed, detail) in results.items():
        say(f"  {'PASS' if passed else 'FAIL'}  {name}: {detail}")
    return results


# ---------------------------------------------------------------------------
# Capability matrix
# ---------------------------------------------------------------------------

def capabilities(found, smoke):
    head("What this machine can do")

    gpu_live = False
    tf_gpu = False
    if smoke:
        passed, detail = smoke.get("torch", (False, ""))
        gpu_live = passed and "cuda=True" in detail
        passed, detail = smoke.get("tensorflow", (False, "gpus=0"))
        tf_gpu = passed and "gpus=0" not in detail

    ok, assets = capture([str(VENV_PY), "-c",
                          "import abi_config as c, json; "
                          "print(json.dumps({k: bool(v['found']) "
                          "for k, v in c.status().items()}))"])
    have = json.loads(assets) if ok and assets else {}

    speed = "full speed" if gpu_live else "works, minutes not seconds"
    rows = [
        ("characterization, liabilities, numbering, paratope, flexibility",
         "yes, always"),
        ("structure prediction, AntiFold, AbLang2, p-IgGen", speed),
        # The quick check skips TensorFlow, so whether Humatch sees the GPU
        # is only known after --check.
        ("humanness (Humatch)",
         ("works (--check tells whether it uses the GPU)" if found["gpu"]
          else "works, on CPU")
         if "tensorflow" not in (smoke or {}) else
         "full speed" if tf_gpu else "works, on CPU"),
        ("light-chain generation (LICHEN)", speed),
        ("OAS search (KA-Search)",
         "yes" if have.get("kasearch_db") else "needs the OAS database"),
        # TAP is an ordinary dependency since it was open-sourced, so it needs
        # no container and no OPIG-internal asset -- only its own executable.
        ("developability (TAP)",
         "yes" if (VENV / "bin" / "TAP").exists() else
         "missing; rebuild the environment"),
    ]
    # Hu-mAb is an optional second opinion that needs an OPIG-internal asset.
    # Outside the group it can never be had, so a row saying so is noise that
    # makes a healthy install read as incomplete. Shown only when it works.
    if have.get("humab_models"):
        rows.append(("humanness (Hu-mAb, optional)", "yes"))
    width = max(len(name) for name, _ in rows)
    for name, verdict in rows:
        say(f"  {name.ljust(width)}   {verdict}")

    if not gpu_live and found["gpu"]:
        say()
        say("  Note: a GPU is present but torch cannot use it. Rebuild with")
        say("  `python3 abi_setup.py --extra gpu`.")


def next_steps(found, smoke):
    head("Next")
    failed = [n for n, (ok, _) in smoke.items() if not ok] if smoke else []
    if failed:
        say(f"  {len(failed)} check(s) failed: {', '.join(failed)}")
        say("  Re-run with --check after fixing, or ask about the error.")
    else:
        say("  Setup is complete. Try asking:")
        say('    "Is this an antibody?"  (paste a VH/VL pair)')
        say('    "Humanize this antibody and give me 5 diverse candidates."')
    say()
    say(f"  Re-check any time:  python3 abi_setup.py --check")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="report only; install and download nothing")
    parser.add_argument("--extra", choices=["gpu", "cpu"],
                        help="force an environment instead of detecting")
    parser.add_argument("--env-dir",
                        help="where to build the environment. Asked on the "
                             "first install, then remembered")
    parser.add_argument("--default-env-dir", help=argparse.SUPPRESS)
    parser.add_argument("--cache-dir",
                        help="where model weights and the OAS database go. "
                             "Asked on the first install, then remembered; "
                             "a new place moves what the old one holds")
    parser.add_argument("--plan", action="store_true",
                        help="print, as JSON, where setup would build and "
                             "download and how much space is free, then exit")
    parser.add_argument("--fetch-weights", action="store_true",
                        help="download every model weight now (1.5 GB) "
                             "instead of each on its tool's first use. "
                             "On a cluster, run this on a login node")
    parser.add_argument("--patch-only", action="store_true",
                        help="re-apply the ImmuneBuilder fix and nothing else")
    parser.add_argument("--oas-tier", default="none",
                        choices=["none", "tiny", "small", "full"],
                        help="which OAS database to fetch. Only KA-Search "
                             "uses it, and it is 2.8 GB at the smallest "
                             "usable tier, so it is not fetched unless "
                             "asked for (default: none)")
    args = parser.parse_args(argv)

    if args.plan:
        where = resolve_locations(args)
        _set_env_dir(where["env"]["path"])
        print(json.dumps(plan(args, detect()), indent=2))
        return 0

    global INSTALL_KEY
    INSTALL_KEY = install_key(args)
    where = resolve_locations(args)
    if not args.check and not args.patch_only and sys.stdin.isatty():
        where = plan(args, detect())          # adds the sizes the question shows
        ask_in_terminal(where)
    _set_env_dir(where["env"]["path"])
    chosen_cache = (Path(where["cache"]["path"])
                    if where["cache"]["from"] == "given"
                    and not os.environ.get("ABI_CACHE") else None)

    say("AbI setup")
    say("=" * len("AbI setup"))

    if args.patch_only:
        done = patch_immunebuilder_threads()
        if done is None:
            say("ImmuneBuilder is not installed in this environment.")
            return 1
        if done is False:
            say("ImmuneBuilder already has the fix. Nothing to do.")
        return 0

    # Only for --check: a build was asked to build HERE, and silently using
    # another environment instead would skip the work the user requested.
    adopted = adopt_recorded_env() if args.check else None

    found = detect()
    report_detection(found)
    extra = choose_extra(found, args.extra)

    if args.check:
        if adopted:
            say()
            say(f"  Checking the environment recorded in config.json:")
            say(f"    {adopted}")
            say( "  (no environment at the path given, so the recorded one is used)")
        if not found["venv"]:
            say()
            say("No environment yet. Run `python3 abi_setup.py` to build it.")
            return 1
        # env.sh is what every skill sources, and it is written by whichever
        # version of this file last ran a full setup. Refreshing it here means
        # an install picks up a corrected env.sh from --check alone, instead of
        # carrying an old one until someone happens to rebuild. Idempotent:
        # the same paths are written back.
        head("Configuration")
        ensure_config()
        head("Assets")
        run([str(VENV_PY), "-m", "abi_weights", "status"])
        run([str(VENV_PY), "-m", "abi_config", "status"])
        smoke = smoke_test(full=True)
        capabilities(found, smoke)
        damaged = damaged_packages()
        if damaged:
            say()
            say(f"  These packages have files missing: {', '.join(damaged)}.")
            say("  Run `python3 abi_setup.py` (without --check) to repair them.")
        if immunebuilder_threads_bug_present():
            say()
            say("  ImmuneBuilder has an upstream bug that makes TAP report no")
            say("  model for some ordinary antibodies. Fix it, instantly:")
            say("      python3 abi_setup.py --patch-only")
        return 0 if smoke and all(ok for ok, _ in smoke.values()) else 1

    if not macos_ready():
        return 1
    if not ensure_uv(found):
        return 1
    if not sync_environment(found, extra):
        return 1

    head("Configuration")
    ensure_config(chosen_cache)
    # Point each package at the weights already in the cache: they moved with
    # the cache, or this is a new environment for a cache that has them.
    # Offline and instant; downloads nothing.
    capture([str(VENV_PY), "-m", "abi_weights", "relink"], timeout=300)
    report_previous_env(where)

    fetch_assets(args.oas_tier, args.fetch_weights)
    smoke = smoke_test(full=args.fetch_weights)
    capabilities(found, smoke)
    next_steps(found, smoke)
    return 0 if smoke and all(ok for ok, _ in smoke.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
