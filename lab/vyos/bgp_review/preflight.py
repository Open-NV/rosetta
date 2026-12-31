"""Pin the IOS XE peer and a second IPv6 session before starting the VyOS guest."""

from pathlib import Path

from lab.vyos.commit_review.sanitize import inputs
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.vyos_paths import require_valid


def verify():
    source = Path(__file__).resolve().parents[3] / "examples/iosxe-bgp-peer.cfg"
    data = to_openconfig(parse("iosxe", source.read_text()), platform="iosxe")
    translated = translate("vyos", from_openconfig(data, platform="vyos"))
    approved = "\n".join(inputs("bgp_review")) + "\n"
    require_valid(approved)
    if not approved.startswith(translated) or len(translated.splitlines()) != 7:
        raise ValueError("The translated VyOS peer changed")
    if translate("vyos", parse("vyos", approved)) != approved:
        raise ValueError("The dual-stack candidate changed")


if __name__ == "__main__":
    verify()
