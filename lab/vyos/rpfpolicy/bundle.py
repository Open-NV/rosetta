"""Build a deterministic, self-contained trial after verifying all four inputs."""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if __package__:
    from . import probe
else:
    sys.path.insert(0, str(ROOT.parents[2]))
    from lab.vyos.rpfpolicy import probe

MEMBERS = (
    ("__main__.py", ROOT / "probe.py"),
    ("transit.py", ROOT.parent / "urpf/probe.py"),
    ("fixed.py", ROOT.parent / "forwarding/probe.py"),
)


def archive():
    for mode in probe.MODES:
        if (ROOT / f"{mode}.set").read_bytes() != probe.candidate(mode).encode("ascii"):
            raise ValueError("Checked input differs from isolated guest plan")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as output:
        for name, path in MEMBERS:
            member = zipfile.ZipInfo(name)
            member.create_system = 3
            member.external_attr = 0o600 << 16
            output.writestr(member, path.read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as handle:
        handle.write(archive())
