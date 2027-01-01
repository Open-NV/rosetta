"""Deterministic guest bundle for the VyOS bridge proxy ARP probe."""

from __future__ import annotations

import ast
import io
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "forwarding"


def archive(*, repeated=False):
    source = (ROOT / "probe.py").read_bytes()
    literal = next(
        node.value
        for node in ast.parse(source).body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "CANDIDATE" for target in node.targets
        )
    )
    if (ROOT / "candidate.set").read_bytes() != ast.literal_eval(literal).encode("ascii"):
        raise ValueError("Bridge proxy candidate differs from guest probe")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        files = [("__main__.py", ROOT / "probe.py"), ("fixed.py", BASE / "probe.py")]
        if repeated:
            files[0] = ("__main__.py", ROOT / "repeated.py")
            files.append(("probe.py", ROOT / "probe.py"))
        for name, path in files:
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
        handle.write(archive(repeated=True))
