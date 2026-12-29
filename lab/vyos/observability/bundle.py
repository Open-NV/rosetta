"""Deterministic ZIP bundle for the VyOS observability readback probe."""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "forwarding"
MEMBERS = (("__main__.py", ROOT / "probe.py"), ("fixed.py", BASE / "probe.py"))

if __package__:
    from . import probe
else:
    sys.path.insert(0, str(ROOT.parents[2]))
    from lab.vyos.observability import probe


def archive(*, ipfix=False):
    source, plan = ("ipfix.set", probe.IPFIX) if ipfix else ("candidate.set", probe.CANDIDATE)
    if (ROOT / source).read_bytes() != plan.encode("ascii"):
        raise ValueError("Checked input differs from the guest plan")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as output:
        members = (
            (("__main__.py", ROOT / "ipfix.py"), ("probe.py", ROOT / "probe.py"), MEMBERS[1])
            if ipfix
            else MEMBERS
        )
        for name, path in members:
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            output.writestr(info, path.read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 2 and sys.argv[2:] != ["ipfix"]:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as handle:
        handle.write(archive(ipfix=len(sys.argv) == 3))
