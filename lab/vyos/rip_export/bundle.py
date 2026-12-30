"""Deterministic, closed guest archive for the RIP export behavior lab."""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "rip"
MEMBERS = (
    ("__main__.py", ROOT / "probe.py"),
    ("export_peer.py", ROOT / "export_peer.py"),
    ("rip_peer.py", BASE / "rip_peer.py"),
    ("base_probe.py", BASE / "probe.py"),
)


def archive() -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as packed:
        for member, path in MEMBERS:
            info = zipfile.ZipInfo(member)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            packed.writestr(info, path.read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as handle:
        handle.write(archive())
