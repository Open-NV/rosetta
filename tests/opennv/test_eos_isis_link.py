import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate

NATIVE = """router isis CORE
 net 49.0001.0000.0000.0003.00
 address-family ipv4 unicast
!
interface Ethernet5
 isis enable CORE
 isis network point-to-point
!
interface Ethernet6
 isis enable CORE
 isis metric 25
!
"""


def test_eos_point_to_point_is_scoped_to_one_activated_interface():
    candidate = parse("eos", NATIVE)
    rendered = translate("eos", candidate)
    assert "interface Ethernet5\n isis enable CORE\n isis network point-to-point" in rendered
    assert "interface Ethernet6\n isis enable CORE\n isis metric 25" in rendered
    assert "isis network point-to-point" not in rendered.split("interface Ethernet6", 1)[1]
    process = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]
    rows = {row["name"]: row for row in process["interface"]}
    assert rows["Ethernet5"]["network-type"] == "point-to-point"
    assert "network-type" not in rows["Ethernet6"]
    assert parse("eos", rendered) == candidate


def test_eos_rejects_duplicate_point_to_point_setting():
    with pytest.raises(ConfigError, match="Duplicate IS-IS setting"):
        parse(
            "eos",
            NATIVE.replace(
                " isis network point-to-point\n",
                " isis network point-to-point\n isis network point-to-point\n",
            ),
        )


@pytest.mark.parametrize(
    "line",
    [
        "isis network p2p",
        "isis network point-to-point extra",
        "isis point-to-point",
    ],
)
def test_eos_rejects_unmodeled_point_to_point_spellings(line):
    bad = NATIVE.replace(" isis network point-to-point", f" {line}")
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("eos", bad)


def test_eos_point_to_point_does_not_translate_to_another_profile():
    candidate = parse("eos", NATIVE)
    with pytest.raises(ConfigError, match="Cross-profile IS-IS rendering is not lossless"):
        translate("iosxe", candidate)
