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


def test_managed_iosxe_trustsec_reference_fixture_and_typed_round_trip():
    rows = json.loads((ROOT / "fixtures/research/iosxe_sdwan.json").read_text())
    case = next(row for row in rows if row["id"] == "iosxe-sdwan-cts-manual")
    expected = {
        "profile": "iosxe_sdwan",
        "manual-interface": [{"interface-name": "GigabitEthernet0/1/2", "manual": True}],
    }
    model = parse("iosxe_sdwan", case["native"])
    assert model["opennv-rosetta:device"]["cisco-trustsec"] == expected
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model


@pytest.mark.parametrize(
    "native,expected",
    [
        (
            "cts sgt 1234\n",
            {"profile": "iosxe_sdwan", "device-sgt": 1234},
        ),
        (
            "cts role-based sgt-map 10.10.1.1 sgt 77\n",
            {
                "profile": "iosxe_sdwan",
                "ipv4-sgt-map": [{"source-ip": "10.10.1.1", "sgt": 77}],
            },
        ),
        (
            "cts sgt 65533\ncts role-based sgt-map 192.0.2.9 sgt 0\n"
            "interface GigabitEthernet0/1/2\n cts manual\n",
            {
                "profile": "iosxe_sdwan",
                "device-sgt": 65533,
                "ipv4-sgt-map": [{"source-ip": "192.0.2.9", "sgt": 0}],
                "manual-interface": [{"interface-name": "GigabitEthernet0/1/2", "manual": True}],
            },
        ),
    ],
)
def test_managed_iosxe_trustsec_documented_global_variants(native, expected):
    model = parse("iosxe_sdwan", native)
    assert model["opennv-rosetta:device"]["cisco-trustsec"] == expected
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        "cts sgt 0\n",
        "cts sgt 65534\n",
        "cts sgt 12 extra\n",
        "cts role-based sgt-map 10.10.1.1 sgt 65536\n",
        "cts role-based sgt-map 010.10.1.1 sgt 77\n",
        "cts role-based sgt-map 10.10.1.1/24 sgt 77\n",
        "cts role-based sgt-map vrf BLUE 10.10.1.1 sgt 77\n",
        "cts role-based sgt-map 10.10.1.1 sgt 77\ncts role-based sgt-map 10.10.1.1 sgt 78\n",
        "interface GigabitEthernet0/1/2\n cts manual\n cts manual\n",
        "interface Serial0/0/0\n cts manual\n",
        "cts role-based monitor enable\n",
    ],
)
def test_managed_iosxe_trustsec_unqualified_or_conflicting_variants_fail(native):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


def test_managed_iosxe_trustsec_profile_and_model_validation():
    from opennv_rosetta.cisco_trustsec import validate

    model = parse("iosxe_sdwan", "cts sgt 42\n")
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe_sdwan",
                "ipv4-sgt-map": [{"source-ip": "10.0.0.1", "sgt": True}],
            }
        )
    with pytest.raises(ConfigError):
        validate({"profile": "iosxe_sdwan", "device-sgt": 4, "monitor-enabled": True})
