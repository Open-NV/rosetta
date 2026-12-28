from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate

ROOT = Path(__file__).parents[2]


def native_cases(profile: str) -> list[dict]:
    rows = json.loads((ROOT / "fixtures/hardware" / f"{profile}.json").read_text())
    return [row for row in rows if row["feature"] == "TrustSec"]


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
def test_existing_trustsec_hardware_examples_parse_and_round_trip(profile: str):
    rows = native_cases(profile)
    assert rows
    for row in rows:
        model = parse(profile, row["native"])
        settings = model["opennv-rosetta:device"]["cisco-trustsec"]
        assert settings["profile"] == profile
        assert (
            parse(profile, translate(profile, model))["opennv-rosetta:device"]["cisco-trustsec"]
            == settings
        )


@pytest.mark.parametrize(
    "profile,native,expected",
    [
        (
            "ios",
            "interface GigabitEthernet2/20\n cts manual\n  policy static sgt 7 trusted\n",
            {
                "profile": "ios",
                "manual-interface": [
                    {"interface-name": "GigabitEthernet2/20", "sgt": 7, "trusted": True}
                ],
            },
        ),
        (
            "ios",
            "interface GigabitEthernet2/21\n cts manual\n  policy static sgt 65533\n",
            {
                "profile": "ios",
                "manual-interface": [{"interface-name": "GigabitEthernet2/21", "sgt": 65533}],
            },
        ),
        (
            "nxos",
            "interface Ethernet2/7\n cts manual\n  policy static sgt 0x21 trusted\n",
            {
                "profile": "nxos",
                "manual-interface": [{"interface-name": "Ethernet2/7", "sgt": 33, "trusted": True}],
            },
        ),
        (
            "nxos",
            "interface Ethernet2/8\n cts manual\n  policy static sgt 65519\n",
            {
                "profile": "nxos",
                "manual-interface": [{"interface-name": "Ethernet2/8", "sgt": 65519}],
            },
        ),
        (
            "iosxe",
            "cts role-based monitor enable\n",
            {"profile": "iosxe", "monitor-enabled": True},
        ),
    ],
)
def test_documented_synthetic_variants_preserve_typed_intent(profile, native, expected):
    model = parse(profile, native)
    assert model["opennv-rosetta:device"]["cisco-trustsec"] == expected
    output = translate(profile, model)
    assert parse(profile, output)["opennv-rosetta:device"]["cisco-trustsec"] == expected


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "interface GigabitEthernet2/20\n cts manual\n"),
        ("ios", "interface GigabitEthernet2/20\n cts manual\n  policy static sgt 0\n"),
        ("ios", "interface GigabitEthernet2/20\n cts manual\n  policy static sgt 65534\n"),
        ("ios", "interface GigabitEthernet2/20\n cts manual\n  policy static sgt 0x21\n"),
        ("nxos", "interface Ethernet2/7\n cts manual\n  policy static sgt 0x1\n"),
        ("nxos", "interface Ethernet2/7\n cts manual\n  policy static sgt 0xfff0\n"),
        ("iosxe", "cts role-based monitor disable\n"),
        ("iosxe", "interface GigabitEthernet1/0/2\n cts manual\n  policy static sgt 7\n"),
        ("ios", "policy static sgt 42\n"),
        ("ios", "interface Serial0/0/0\n cts manual\n  policy static sgt 42\n"),
        ("nxos", "interface Ethernet2/7\n cts manual\n  sap pmk deadbeef modelist null\n"),
        (
            "ios",
            "interface GigabitEthernet2/20\n cts manual\n  policy static sgt 42\n  policy static sgt 43\n",
        ),
    ],
)
def test_unsupported_or_unsafe_shapes_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_profile_rebinding_is_rejected():
    model = parse("nxos", "interface Ethernet2/7\n cts manual\n  policy static sgt 0x21\n")
    with pytest.raises(ConfigError):
        translate("ios", model)


def test_manual_tags_remain_bound_to_their_ports():
    from opennv_rosetta.cisco_trustsec import validate

    native = (
        "interface Ethernet1/5\n cts manual\n  policy static sgt 0xffef trusted\n"
        "interface Ethernet1/8\n cts manual\n  policy static sgt 2\n"
    )
    model = parse("nxos", native)
    assert parse("nxos", translate("nxos", model)) == model
    assert "policy static sgt 0xffef trusted" in translate("nxos", model)
    with pytest.raises(ConfigError):
        parse("nxos", native + native)
    with pytest.raises(ConfigError):
        validate({"profile": []})


def test_global_monitor_spellings_do_not_collapse_without_device_evidence():
    procedure = "cts role-based monitor all\n"
    example = "cts role-based monitor enable\n"
    explicit = parse("iosxe", procedure)
    assert explicit != parse("iosxe", example)
    assert translate("iosxe", explicit) == procedure
    assert translate("iosxe", parse("iosxe", example)) == example
    for malformed in (
        procedure + example,
        procedure + procedure,
        "cts role-based monitor permissions from 2 to 3 ipv4\n",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe", malformed)
    explicit["opennv-rosetta:device"]["cisco-trustsec"]["monitor-keyword"] = "all\nextra"
    with pytest.raises(ConfigError):
        translate("iosxe", explicit)
