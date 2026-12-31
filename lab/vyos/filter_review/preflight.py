"""Only boot the reviewed IOS XE to VyOS translations, with complete policies."""

from pathlib import Path

from lab.vyos.commit_review.sanitize import inputs
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

EXAMPLES = Path(__file__).resolve().parents[3] / "examples"
SOURCES = ("iosxe-bgp-filters.cfg", "iosxe-bgp-ipv6-filters.cfg")


def verify():
    approved = inputs("filter_review")
    accumulated = []
    for file, end in zip(SOURCES, (20, 38), strict=True):
        source = parse("iosxe", (EXAMPLES / file).read_text())
        data = to_openconfig(source, platform="iosxe")
        target = from_openconfig(data, platform="vyos")
        translated = translate("vyos", target)
        if (
            check_references(target)
            or to_openconfig(parse("vyos", translated), platform="vyos") != data
        ):
            raise ValueError("VyOS would change the peer or its filters")
        # Only the AS and router ID are repeated between the two examples.
        rows = translated.splitlines()
        common = set(rows) & set(accumulated)
        if common != (
            {
                "set protocols bgp system-as 64512",
                "set protocols bgp parameters router-id 192.0.2.101",
            }
            if accumulated
            else set()
        ):
            raise ValueError("Unexpected shared BGP settings")
        accumulated.extend(row for row in rows if row not in common)
        if approved[:end] != accumulated:
            raise ValueError("The reviewed routing policy changed")
        combined = "\n".join(accumulated) + "\n"
        require_valid(combined)
        device = parse("vyos", combined)
        if check_references(device):
            raise ValueError("Incomplete VyOS policy after combining peers")
        to_openconfig(device, platform="vyos")
    if approved != accumulated:
        raise ValueError("Unexpected commands after the reviewed examples")


if __name__ == "__main__":
    verify()
