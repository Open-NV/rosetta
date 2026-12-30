"""Build the fixed guest entry point and the existing MACsec preflight helpers."""

import io
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEMBERS = {
    "__main__.py": HERE / "probe.py",
    "base_probe.py": HERE.parent / "macsec/probe.py",
    "recovery.py": HERE.parent / "macsec_recovery/probe.py",
}


def archive():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as bundle:
        for name, path in MEMBERS.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            bundle.writestr(info, path.read_bytes())
    return stream.getvalue()


if __name__ == "__main__":
    with Path(sys.argv[1]).open("xb") as target:
        target.write(archive())
