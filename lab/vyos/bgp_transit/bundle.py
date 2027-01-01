"""Assemble the deterministic guest-only executable without Docker files or local secrets."""

import hashlib
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FILES = (
    "lab/vyos/forwarding/probe.py",
    "lab/eos/peer/peer_worker.py",
    "lab/eos/ipv6/peer_worker.py",
    "lab/vyos/filter_review/candidate.set",
    "lab/vyos/bgp_transit/support.set",
    "lab/vyos/bgp_transit/probe.py",
    "lab/vyos/bgp_transit/peer.py",
    "lab/vyos/bgp_transit/traffic.py",
)
SUPPORT_SHA = "84b5a6e21b47b04d25ef926091cd4bdaa4b1eb7fa7bc945152c47c134c77cccd"
ENTRYPOINT = b"from lab.vyos.bgp_transit.probe import main\nraise SystemExit(main())\n"


def verify():
    from lab.vyos.bgp_transit.probe import INPUTS, planned
    from lab.vyos.filter_review.preflight import verify as verify_policy
    from opennv_rosetta import parse, translate
    from opennv_rosetta.references import check_references
    from opennv_rosetta.vyos_paths import require_valid

    verify_policy()
    if hashlib.sha256((ROOT / INPUTS[1]).read_bytes()).hexdigest() != SUPPORT_SHA:
        raise ValueError("Unexpected lab interfaces or routes")
    candidate = "\n".join(planned()) + "\n"
    require_valid(candidate)
    model = parse("vyos", candidate)
    if check_references(model) or parse("vyos", translate("vyos", model)) != model:
        raise ValueError("Incomplete or changed VyOS candidate")


def archive(files=FILES, entrypoint=ENTRYPOINT):
    contents = {"__main__.py": entrypoint}
    for name in files:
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
    verify()
    with Path(sys.argv[1]).open("xb") as stream:
        stream.write(archive())
