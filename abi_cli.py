"""Run AbI's antibody tools from the command line, with no model involved.

    python -m abi_cli list
    python -m abi_cli run_tap --heavy QVQ... --light DIQ...
    python -m abi_cli anarci_number --sequence QVQ... --chain-name VH
    python -m abi_cli run_tap --args batch.json --run-dir outputs/run7

Every tool, its parameters and its defaults come from the `execute_*`
functions in `claude_agent.py`, so this stays in step with them on its own.

The result is printed as JSON on stdout. Progress and warnings from the
underlying tools go to stderr, so `... | jq` works. The exit status is 0 when
the tool reported success and 1 when it did not, which makes a shell loop over
many sequences possible without parsing the output.

The tools write their artefacts (models, TAP directories, reports) into the
working directory, so give long runs a directory of their own with --run-dir.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
from pathlib import Path

import abi_config
import abi_tools


@contextlib.contextmanager
def working_directory(path):
    """Run inside `path`, then come back, even if the tool raises."""
    if path is None:
        yield
        return
    target = Path(path).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    previous = Path.cwd()
    os.chdir(target)
    try:
        yield
    finally:
        os.chdir(previous)


def build_parser(tools: dict) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="abi", description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="tool", metavar="TOOL")

    listing = subparsers.add_parser("list", help="list the tools and exit")
    listing.add_argument("--json", action="store_true",
                         help="print the tools and their schemas as JSON")

    for name, tool in sorted(tools.items()):
        sub = subparsers.add_parser(
            name, help=tool.summary, description=tool.description,
            formatter_class=argparse.RawDescriptionHelpFormatter)
        for p in tool.params:
            if p.type == "boolean":
                # --cpu / --no-cpu, so a default of True can be turned off.
                sub.add_argument(p.flag, dest=p.name,
                                 action=argparse.BooleanOptionalAction,
                                 default=None,
                                 help=f"default: {p.default!r}")
                continue
            hint = {"array": "LIST", "object": "JSON", "integer": "N",
                    "number": "X"}.get(p.type, p.type.upper())
            help_text = ("required" if p.required
                         else f"default: {p.default!r}" if p.default is not None
                         else "optional")
            sub.add_argument(p.flag, dest=p.name, metavar=hint,
                             default=None, help=help_text)
        sub.add_argument("--args", metavar="FILE", default=None,
                         help="read arguments from a JSON file, or - for stdin; "
                              "flags given as well take precedence")
        sub.add_argument("--run-dir", metavar="DIR", default=None,
                         help="run in this directory (created if needed), so "
                              "the tool's output files land there")
        sub.add_argument("--compact", action="store_true",
                         help="print the result as one line of JSON")
    return parser


def collect_arguments(tool, namespace) -> dict:
    """Merge --args JSON with the individual flags, flags winning."""
    arguments = {}
    if namespace.args:
        text = sys.stdin.read() if namespace.args == "-" \
            else Path(namespace.args).expanduser().read_text()
        loaded = json.loads(text)
        if not isinstance(loaded, dict):
            raise ValueError("--args must hold a JSON object of arguments")
        arguments.update(loaded)
    for p in tool.params:
        raw = getattr(namespace, p.name, None)
        if raw is None:
            continue
        arguments[p.name] = raw if not isinstance(raw, str) \
            else abi_tools.coerce(p, raw)
    return arguments


def main(argv=None) -> int:
    tools = abi_tools.discover()
    parser = build_parser(tools)
    namespace = parser.parse_args(argv)

    if namespace.tool is None:
        parser.print_help()
        return 2

    if namespace.tool == "list":
        if namespace.json:
            print(json.dumps([{"name": t.name, "summary": t.summary,
                               "description": t.description,
                               "inputSchema": t.schema}
                              for t in tools.values()], indent=2))
        else:
            width = max(len(n) for n in tools)
            for name, tool in sorted(tools.items()):
                print(f"{name:<{width}}  {tool.summary}")
            print(f"\n{len(tools)} tools. "
                  f"`python -m abi_cli <tool> --help` for one tool's arguments.")
        return 0

    tool = tools[namespace.tool]
    try:
        arguments = collect_arguments(tool, namespace)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"success": False, "error": str(exc)}), file=sys.stderr)
        return 1

    # Anything a tool prints -- including the progress of a first-use weight
    # download -- goes to stderr, so stdout holds the JSON result alone.
    with working_directory(namespace.run_dir), \
            abi_config.stdout_to_stderr(), \
            contextlib.redirect_stdout(sys.stderr):
        result = abi_tools.invoke(tool, arguments)

    indent = None if namespace.compact else 2
    print(json.dumps(result, indent=indent, default=str))
    return 0 if result.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
