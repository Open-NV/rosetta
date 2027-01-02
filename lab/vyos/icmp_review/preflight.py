"""Validate the reviewed, unattached IOS XE definition before booting VyOS."""

from pathlib import Path

from lab.vyos.commit_review.sanitize import inputs
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.vyos_paths import require_valid


def definition():
    source = Path(__file__).resolve().parents[3] / "fixtures/devices/acl/icmpv6/iosxe.cfg"
    rules = source.read_text().partition("interface ")[0]
    return to_openconfig(parse("iosxe", rules), platform="iosxe")


def verify():
    data = definition()
    native = translate("vyos", from_openconfig(data, platform="vyos"))
    if native.splitlines() != inputs("icmp_review"):
        raise ValueError("Unexpected ICMPv6 translation")
    require_valid(native)
    if to_openconfig(parse("vyos", native), platform="vyos") != data:
        raise ValueError("Lost ICMPv6 rule fields")


if __name__ == "__main__":
    verify()
