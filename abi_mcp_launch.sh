#!/bin/sh
# Start AbI's MCP server, from a plugin install or from a checkout.
#
# Why a launcher rather than `"command": "python"` in the JSON: the server
# has to run under the interpreter AbI was installed into, which is wherever
# `abi_setup.py` put it -- a path recorded in ~/.config/abi/env.sh. A JSON
# config cannot source a shell file, and a hard-coded path works only on the
# machine it was written on.
#
# Everything this prints goes to stderr. Stdout is the JSON-RPC stream, and
# one stray line on it breaks the protocol before the first message.

set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
server="$here/abi_mcp.py"
env_file="${XDG_CONFIG_HOME:-$HOME/.config}/abi/env.sh"

# env.sh prints its own warnings, and repairs AbI_HOME when a plugin update
# has moved the code. Sourced with stdout pointed at stderr for the same
# reason as above.
if [ -f "$env_file" ]; then
    # shellcheck disable=SC1090
    . "$env_file" >&2 || true
fi

# An interpreter that exists is not an interpreter that works: a half-built
# venv -- one a setup created and never filled -- is executable and imports
# nothing, and every tool then fails on "No module named pandas" with no clue
# as to which Python is at fault. So each candidate is asked.
usable() {
    [ -x "$1" ] || return 1
    "$1" - <<'PY' >/dev/null 2>&1
import importlib.util as u, sys
sys.exit(0 if all(u.find_spec(m) for m in ("pandas", "numpy")) else 1)
PY
}

python=""
first=""
for guess in "${AbI_PYTHON:-}" "$here/.venv/bin/python" "$here/venv/bin/python"; do
    [ -n "$guess" ] && [ -x "$guess" ] || continue
    [ -n "$first" ] || first="$guess"
    if usable "$guess"; then
        python="$guess"
        break
    fi
done

if [ -z "$python" ]; then
    if [ -n "$first" ]; then
        echo "AbI: $first has none of AbI's packages -- an empty environment." >&2
    else
        echo "AbI: no interpreter to run the panel server with." >&2
    fi
    echo "AbI: run /abi:setup to build it, or point AbI_PYTHON in $env_file" >&2
    echo "AbI: at a Python that has AbI installed." >&2
    exit 1
fi

if [ ! -f "$server" ]; then
    echo "AbI: $server is missing, so there is no panel server to start." >&2
    exit 1
fi

# `exec`, so the host's signals reach Python rather than this shell.
exec "$python" "$server" "$@"
