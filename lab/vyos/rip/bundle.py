"""Build the same two-file Python archive on the host before and after a trial."""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def archive() -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as bundle:
        for member, filename in (("__main__.py", "probe.py"), ("rip_peer.py", "rip_peer.py")):
            info = zipfile.ZipInfo(member)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            bundle.writestr(info, (ROOT / filename).read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    with Path(sys.argv[1]).open("xb") as handle:
        handle.write(archive())
