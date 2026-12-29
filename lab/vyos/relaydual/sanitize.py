"""Compare a single relaydual transcript against its fixed dual-stack candidate."""

import sys
from pathlib import Path

from lab.vyos.relayedge.sanitize import sanitize

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: sanitize.py SCRATCH CAPTURE_DIR")
    raise SystemExit(
        sanitize(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), "relaydual")
    )
