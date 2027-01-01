"""Deterministic guest bundle for VyOS isolated bridge member qualification."""

from __future__ import annotations

import ast
import io
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "forwarding"


def archive():
    source = (ROOT / "probe.py").read_bytes()
    literal = next(
        node.value
        for node in ast.parse(source).body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "CANDIDATE" for t in node.targets)
    )
    if (ROOT / "candidate.set").read_bytes() != ast.literal_eval(literal).encode("ascii"):
        raise ValueError("Bridge isolation candidate differs from guest probe")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, path in (("__main__.py", ROOT / "probe.py"), ("fixed.py", BASE / "probe.py")):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            archive.writestr(info, path.read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as handle:
        handle.write(archive())
