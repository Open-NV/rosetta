"""Deterministic local ZIP for the isolated Ethernet reverse-path lab."""

from __future__ import annotations

import ast
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "forwarding"
MEMBERS = (
    ("__main__.py", ROOT / "probe.py"),
    ("fixed.py", BASE / "probe.py"),
)


def archive() -> bytes:
    assignments = [
        stmt.value
        for stmt in ast.parse((ROOT / "probe.py").read_bytes()).body
        if isinstance(stmt, ast.Assign)
        and any(isinstance(x, ast.Name) and x.id == "BASE" for x in stmt.targets)
    ]
    (value,) = assignments
    text = ast.literal_eval(value)
    for mode in ("strict", "loose", "disable"):
        if (ROOT / f"{mode}.set").read_text("ascii") != text.replace(
            "validation strict", "validation " + mode
        ):
            raise ValueError("Checked VyOS input does not match the guest plan")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as bundle:
        for member, path in MEMBERS:
            info = zipfile.ZipInfo(member)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            bundle.writestr(info, path.read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as handle:
        handle.write(archive())
