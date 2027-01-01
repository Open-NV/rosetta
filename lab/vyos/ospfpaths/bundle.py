"""Build the deterministic, minimal OSPF paths guest archive."""

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = {
    "__main__.py": ROOT / "probe.py",
    "fixed.py": ROOT.parent / "pref64/probe.py",
}


def archive():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as bundle:
        for member, path in FILES.items():
            entry = zipfile.ZipInfo(member)
            entry.create_system = 3
            entry.external_attr = 0o600 << 16
            bundle.writestr(entry, path.read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as f:
        f.write(archive())
