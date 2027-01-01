"""Prepare only the fixed OpenConfig prefix-limit trial for the signed VyOS guest."""

import hashlib
import json
import sys
from pathlib import Path

from lab.vyos.bgp_transit import bundle

NATIVE = "examples/vyos-bgp-limits.set"
FILES = tuple(path for path in bundle.FILES if path.endswith(".py")) + (
    NATIVE,
    "lab/vyos/bgp_limits/peer.py",
    "lab/vyos/bgp_limits/probe.py",
)
ENTRYPOINT = b"from lab.vyos.bgp_limits.probe import main\nraise SystemExit(main())\n"
DIGEST = "fd3b6a996afad32335cb33168eac19bbfe018391834bd7fe22823213618136ef"


def verify():
    from opennv_rosetta import parse, translate
    from opennv_rosetta.openconfig import from_openconfig, to_openconfig
    from opennv_rosetta.vyos_paths import require_valid

    source = (bundle.ROOT / "examples/iosxe-bgp-limits.cfg").read_text("ascii")
    config = to_openconfig(parse("iosxe", source), platform="iosxe")
    if config != json.loads((bundle.ROOT / "examples/iosxe-bgp-limits.json").read_bytes()):
        raise ValueError("OpenConfig changed")
    target = translate("vyos", from_openconfig(config, platform="vyos"))
    if (
        target.encode("ascii") != (bundle.ROOT / NATIVE).read_bytes()
        or hashlib.sha256(target.encode("ascii")).hexdigest() != DIGEST
    ):
        raise ValueError("Unexpected VyOS commands")
    require_valid(target)
    if to_openconfig(parse("vyos", target), platform="vyos") != config:
        raise ValueError("Prefix limits changed during conversion")


def archive():
    return bundle.archive(FILES, ENTRYPOINT)


if __name__ == "__main__":
    verify()
    with Path(sys.argv[1]).open("xb") as stream:
        stream.write(archive())
