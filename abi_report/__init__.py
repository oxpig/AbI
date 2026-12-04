"""abi_report - static HTML reports for AbI optimization runs.

Read-only. Points at an existing run directory under outputs/ and renders a
self-contained report.html. Never writes into the run directory unless asked.
"""

__version__ = "0.1.0"

from pathlib import Path

STATIC = Path(__file__).resolve().parent / "static"
VIEWER = STATIC / "3Dmol-min.js"
VIEWER_LICENSE = STATIC / "3Dmol-min.js.LICENSE.txt"


def viewer_js() -> str:
    """The 3Dmol library with its licence notice attached, for inlining.

    Both reports inline the library, so every rendered page is itself a
    redistribution of 3Dmol.js -- and of pako, iobuffer, netcdfjs and
    upng-js, which webpack bundled into that one file. The library's first
    line points at a sidecar file for the notices; attaching it here is what
    makes the notices travel with the code instead of staying behind in the
    repository.
    """
    js = VIEWER.read_text(errors="ignore")
    try:
        notice = VIEWER_LICENSE.read_text(errors="ignore")
    except OSError:
        return js          # a notice that is missing must not break a report
    return "/*\n" + notice.replace("*/", "*\\/") + "\n*/\n" + js
