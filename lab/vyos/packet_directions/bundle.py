"""Combine the pinned monitor harness and four fixed directional test cases."""

import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGINAL = "266a4229172689ea0670d7cb3c777a280efcd9a61f226710bf2eb337da2ec14f"


def archive():
    # The original preflight verifies the exact standalone /run/rosetta.py path.
    harness = (HERE.parent / "packet_monitor/probe.py").read_bytes()
    guard = b'if __name__ == "__main__":\n    raise SystemExit(main())\n'
    if hashlib.sha256(harness).hexdigest() != ORIGINAL or not harness.endswith(guard):
        raise ValueError("Review changes to the isolated monitor probe")
    return harness.removesuffix(guard) + (HERE / "directions.py").read_bytes()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as stream:
        stream.write(archive())
