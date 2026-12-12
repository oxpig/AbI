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

python="${AbI_PYTHON:-}"
if [ -z "$python" ] || [ ! -x "$python" ]; then
    # A checkout someone is developing in, before `abi_setup.py` has run.
    for guess in "$here/.venv/bin/python" "$here/venv/bin/python"; do
        if [ -x "$guess" ]; then
            python="$guess"
            break
        fi
    done
fi

if [ -z "$python" ] || [ ! -x "$python" ]; then
    echo "AbI: no interpreter to run the panel server with." >&2
    echo "AbI: expected AbI_PYTHON in $env_file. Run /abi:setup first." >&2
    exit 1
fi

if [ ! -f "$server" ]; then
    echo "AbI: $server is missing, so there is no panel server to start." >&2
    exit 1
fi

# `exec`, so the host's signals reach Python rather than this shell.
exec "$python" "$server" "$@"
