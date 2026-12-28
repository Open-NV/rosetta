import json

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_prefix_sets import config_db, validate
from opennv_rosetta.sonic_prefix_sets import parse as parse_tables


def native():
    return {
        "PREFIX_SET": {
            "LAB-V4": {},
            "LAB-V6": {"mode": "IPv6"},
        },
        "PREFIX": {
            "LAB-V4|10|198.51.100.0/24|exact": {"action": "permit"},
            "LAB-V4|20|203.0.113.0/24|24..28": {"action": "deny"},
            "LAB-V6|2001:db8:120::/48|exact": {"action": "permit"},
        },
    }


def test_sequenced_and_unsequenced_rows_round_trip_preserving_defaults_and_order():
    typed = parse_tables(native())
    assert typed == {
        "profile": "sonic",
        "prefix-set": [
            {
                "name": "LAB-V4",
                "sequenced-prefix": [
                    {
                        "ip-prefix": "198.51.100.0/24",
                        "masklength-range": "exact",
                        "sequence-number": 10,
                        "action": "permit",
                    },
                    {
                        "ip-prefix": "203.0.113.0/24",
                        "masklength-range": "24..28",
                        "sequence-number": 20,
                        "action": "deny",
                    },
                ],
            },
            {
                "name": "LAB-V6",
                "mode": "IPv6",
                "unsequenced-prefix": [
                    {
                        "ip-prefix": "2001:db8:120::/48",
                        "masklength-range": "exact",
                        "action": "permit",
                    }
                ],
            },
        ],
    }
    assert config_db(typed) == native()


def test_public_sonic_parse_translate_replays_prefix_set_rows():
    model = parse("sonic", json.dumps(native()))
    output = json.loads(translate("sonic", model))
    assert output["PREFIX_SET"] == native()["PREFIX_SET"]
    assert output["PREFIX"] == native()["PREFIX"]


@pytest.mark.parametrize(
    "changes",
    [
        {"PREFIX_SET": {"LAB": {"mode": "IPv4"}}, "PREFIX": {"LAB|1|2001:db8::/32|exact": {}}},
        {"PREFIX_SET": {"LAB": {}}, "PREFIX": {"LAB|0|192.0.2.0/24|exact": {}}},
        {"PREFIX_SET": {"LAB": {}}, "PREFIX": {"LAB|4294967296|192.0.2.0/24|exact": {}}},
        {"PREFIX_SET": {"LAB": {}}, "PREFIX": {"LAB|1|192.0.2.0/24|23..25": {}}},
        {"PREFIX_SET": {"LAB": {}}, "PREFIX": {"LAB|1|192.0.2.0/24|25..24": {}}},
        {"PREFIX_SET": {"LAB": {}}, "PREFIX": {"LAB|1|192.0.2.1/24|exact": {}}},
        {"PREFIX_SET": {"LAB": {}}, "PREFIX": {"LAB|1|192.0.2.0/24|exact": {"action": "reject"}}},
        {"PREFIX_SET": {}, "PREFIX": {"MISSING|192.0.2.0/24|exact": {}}},
        {"PREFIX_SET": {"LAB": {}}, "PREFIX": {"LAB|1|192.0.2.0/24": {}}},
    ],
)
def test_bad_native_rows_are_rejected(changes):
    with pytest.raises(ConfigError):
        parse_tables(changes)


def test_duplicate_sequence_and_duplicate_unsequenced_member_rejected():
    duplicate_sequence = {
        "profile": "sonic",
        "prefix-set": [
            {
                "name": "LAB",
                "sequenced-prefix": [
                    {
                        "sequence-number": 1,
                        "ip-prefix": "192.0.2.0/24",
                        "masklength-range": "exact",
                    },
                    {
                        "sequence-number": 1,
                        "ip-prefix": "198.51.100.0/24",
                        "masklength-range": "exact",
                    },
                ],
            }
        ],
    }
    duplicate_unsequenced = {
        "profile": "sonic",
        "prefix-set": [
            {
                "name": "LAB",
                "unsequenced-prefix": [
                    {"ip-prefix": "192.0.2.0/24", "masklength-range": "exact"},
                    {"ip-prefix": "192.0.2.0/24", "masklength-range": "exact"},
                ],
            }
        ],
    }
    for candidate in (duplicate_sequence, duplicate_unsequenced):
        with pytest.raises(ConfigError):
            validate(candidate)


def test_edits_validate_family_range_mode_and_action():
    typed = parse_tables(native())
    typed["prefix-set"][0]["sequenced-prefix"][0]["masklength-range"] = "25..24"
    with pytest.raises(ConfigError):
        config_db(typed)

    typed = parse_tables(native())
    typed["prefix-set"][1]["mode"] = "IPv4"
    with pytest.raises(ConfigError):
        config_db(typed)

    typed = parse_tables(native())
    typed["prefix-set"][0]["sequenced-prefix"][0]["action"] = "permit-all"
    with pytest.raises(ConfigError):
        config_db(typed)


def test_native_projection_rejects_duplicate_rows():
    from opennv_rosetta.sonic_prefix_sets import Projection

    projection = Projection("sonic")

    class Statement:
        parents = ("PREFIX_SET",)
        command = "LAB"
        fields = {}

    assert projection.consume(Statement())
    with pytest.raises(ConfigError):
        projection.consume(Statement())
