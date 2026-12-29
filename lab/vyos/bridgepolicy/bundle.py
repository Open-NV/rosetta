"""Deterministic guest bundle for the VyOS bridge policy probe."""

from __future__ import annotations

import ast
import io
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "forwarding"
MEMBERS = (("__main__.py", ROOT / "probe.py"), ("fixed.py", BASE / "probe.py"))


def archive():
    # The exact text sent by the guest must equal the input preflighted on the host.
    (literal,) = (
        node.value
        for node in ast.parse((ROOT / "probe.py").read_bytes()).body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "CANDIDATE" for target in node.targets
        )
    )
    if (ROOT / "candidate.set").read_bytes() != ast.literal_eval(literal).encode("ascii"):
        raise ValueError("Bridge policy candidate differs from the guest probe")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as bundle:
        for member, path in MEMBERS:
            info = zipfile.ZipInfo(member)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            bundle.writestr(info, path.read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as handle:
        handle.write(archive())
