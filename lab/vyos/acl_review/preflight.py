"""Only the approved unbound dual-stack definitions may enter this guest."""

from pathlib import Path

from lab.vyos.commit_review.sanitize import inputs
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.vyos_paths import require_valid


def verify():
    approved = inputs("acl_review")
    source = Path(__file__).resolve().parents[3] / "fixtures/devices/acl/ios-definitions.cfg"
    data = to_openconfig(parse("ios", source.read_text()), platform="ios")
    target = from_openconfig(data, platform="vyos")
    native = translate("vyos", target)
    if (
        native.splitlines() != approved
        or to_openconfig(parse("vyos", native), platform="vyos") != data
    ):
        raise ValueError("Unexpected or incomplete filter translation")
    require_valid(native)


if __name__ == "__main__":
    verify()
