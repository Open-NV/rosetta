"""Deterministic local ZIP for the isolated Ethernet QoS lab."""

from __future__ import annotations

import hashlib
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "forwarding"
MEMBERS = (
    ("__main__.py", ROOT / "probe.py"),
    ("base_probe.py", BASE / "probe.py"),
    ("candidate.set", ROOT / "candidate.set"),
)


def archive(*, trial=3) -> bytes:
    if trial not in (1, 2, 3, 4):
        raise ValueError("Unknown trial")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as bundle:
        entries = MEMBERS
        if trial == 4:
            entries = (
                ("__main__.py", ROOT / "ethernet.py"),
                ("isolated.py", ROOT / "isolated.py"),
                ("worker.py", ROOT / "probe.py"),
                MEMBERS[1],
                ("candidate.set", ROOT / "ethernet.set"),
            )
        elif trial == 3:
            entries = (
                ("__main__.py", ROOT / "isolated.py"),
                ("worker.py", ROOT / "probe.py"),
                *MEMBERS[1:],
            )
        for member, path in entries:
            info = zipfile.ZipInfo(member)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            data = path.read_bytes()
            if trial in (1, 2):
                # Historical trials used a cumulative readback and a different pinned input.
                first = (ROOT / ("original.set" if trial == 1 else "second.set")).read_bytes()
                if member == "candidate.set":
                    data = first
                elif member == "__main__.py":
                    pinned = hashlib.sha256((ROOT / "candidate.set").read_bytes()).hexdigest()
                    if data.count(pinned.encode()) != 1:
                        raise ValueError("Candidate digest not pinned")
                    data = data.replace(pinned.encode(), hashlib.sha256(first).hexdigest().encode())
            bundle.writestr(info, data)
    return stream.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 2 and sys.argv[2:] != ["qos-ethernet"]:
        raise SystemExit(2)
    with Path(sys.argv[1]).open("xb") as handle:
        handle.write(archive(trial=4 if len(sys.argv) == 3 else 3))
