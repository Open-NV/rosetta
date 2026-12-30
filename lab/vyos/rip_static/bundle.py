"""Build a deterministic, fixed-input guest probe archive."""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "rip" / "probe.py"


def archive() -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as bundle:
        for name, path in (("__main__.py", ROOT / "probe.py"), ("base_probe.py", BASE)):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            bundle.writestr(info, path.read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as handle:
        handle.write(archive())
