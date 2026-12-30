"""Assemble the deterministic guest-only executable without Docker files or local secrets."""

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FILES = (
    "lab/c8000v/bfd_path.py",
    "lab/c8000v/bfd_wire.py",
    "lab/c8000v/rip_peer.py",
    "lab/vyos/forwarding/probe.py",
    "lab/vyos/bfd_static/candidate.set",
    "lab/vyos/bfd_static/probe.py",
    "lab/vyos/bfd_static/peer.py",
)
ENTRYPOINT = b"from lab.vyos.bfd_static.probe import main\nraise SystemExit(main())\n"


def archive():
    contents = {"__main__.py": ENTRYPOINT}
    for name in FILES:
        for directory in Path(name).parents:
            if directory != Path("."):
                contents.setdefault(directory.as_posix() + "/__init__.py", b"")
        contents[name] = (ROOT / name).read_bytes()
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", compression=zipfile.ZIP_STORED) as z:
        for name, data in contents.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            z.writestr(info, data)
    raw = result.getvalue()
    if not 1000 <= len(raw) <= 99999:
        raise ValueError("Guest disk outside serial verifier limits")
    return raw


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as stream:
        stream.write(archive())
