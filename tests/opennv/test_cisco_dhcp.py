"""Tests for the profile-bound Cisco DHCPv4 server projection."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.cisco_dhcp import Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(profile, native):
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    result = projection.data()
    assert result is not None
    validate(result)
    return result


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "ios",
            "ip dhcp excluded-address 192.0.2.1 192.0.2.20\n"
            "ip dhcp pool LAB-USERS\n network 192.0.2.0 255.255.255.0\n"
            " default-router 192.0.2.1\n dns-server 198.51.100.53\n lease 0 8\n!\n",
        ),
        (
            "iosxe",
            "ip dhcp pool LAB-IOT\n network 198.51.100.0 255.255.255.0\n"
            " default-router 198.51.100.1\n dns-server 192.0.2.53 192.0.2.54\n!\n",
        ),
        (
            "iosxe_sdwan",
            "ip dhcp pool LAB-SERVICE\n vrf 25\n network 192.0.2.0 255.255.255.0\n"
            " default-router 192.0.2.1\n redundancy 2\n!\n",
        ),
        (
            "iosxr",
            "pool vrf default ipv4 LAB-POOL\n network 192.0.2.0/24 default-router 192.0.2.1\n !\n"
            "dhcp ipv4\n"
            " profile LAB-SERVER server\n  lease 1 0 0\n  dns-server 198.51.100.53\n  pool LAB-POOL\n !\n",
        ),
    ],
)
def test_profile_round_trip(profile, native):
    model = project(profile, native)
    assert render(profile, model) == native
    assert project(profile, render(profile, model)) == model


def test_unrelated_native_is_not_consumed():
    projection = Projection("ios")
    statement = inspect("ios", "hostname LAB-RTR\n").statements[0]
    assert projection.consume(statement) is False
    assert projection.data() is None


def test_ios_option_150_is_ordered_and_scoped_to_pool():
    native = (
        "ip dhcp pool LAB-VOICE\n network 198.51.100.0 255.255.255.0\n"
        " default-router 198.51.100.1\n option 150 ip 198.51.100.10 198.51.100.11\n"
    )
    model = project("ios", native)
    assert model["pool"][0]["option-150"] == ["198.51.100.10", "198.51.100.11"]
    assert render("ios", model) == native + "!\n"


def test_ios_network_prefix_normalizes_and_masks_remain_strict():
    native = "ip dhcp pool LAB\n network 192.0.2.0/24\n"
    model = project("ios", native)
    assert model["pool"][0]["network"] == "192.0.2.0/24"
    assert render("ios", model) == "ip dhcp pool LAB\n network 192.0.2.0 255.255.255.0\n!\n"
    with pytest.raises(ConfigError):
        project("ios", "ip dhcp pool LAB\n network 192.0.2.0 255.0.255.0\n")


def test_overlapping_pool_and_exclusion_scopes_are_rejected():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "pool": [
                    {"name": "A", "network": "192.0.2.0/24"},
                    {"name": "B", "network": "192.0.2.128/25"},
                ],
            }
        )
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "ios",
                "pool": [{"name": "A", "network": "192.0.2.0/24"}],
                "excluded-address": [
                    {"start": "192.0.2.2", "end": "192.0.2.10"},
                    {"start": "192.0.2.9", "end": "192.0.2.20"},
                ],
            }
        )


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "ip dhcp pool LAB\n default-router 192.0.2.1\n"),
        ("ios", "ip dhcp pool LAB\n network 192.0.2.1 255.255.255.0\n"),
        (
            "ios",
            "ip dhcp pool LAB\n network 192.0.2.0 255.255.255.0\n network 192.0.2.0 255.255.255.0\n",
        ),
        ("iosxe_sdwan", "ip dhcp pool LAB\n network 192.0.2.0 255.255.255.0\n vrf 512\n"),
        ("iosxe_sdwan", "ip dhcp pool LAB\n network 192.0.2.0 255.255.255.0\n lease 0 8\n"),
        ("iosxr", "dhcp ipv4\n profile LAB server\n  pool MISSING\n !\n"),
        ("iosxr", "dhcp ipv4\n pool vrf default ipv4 LAB\n network 192.0.2.0/24\n !\n"),
    ],
)
def test_invalid_or_incomplete_config_rejected(profile, native):
    with pytest.raises(ConfigError):
        validate(project(profile, native))


def test_duplicate_exclusion_and_foreign_profile_rejected():
    with pytest.raises(ConfigError):
        project("ios", "ip dhcp excluded-address 192.0.2.1\nip dhcp excluded-address 192.0.2.1\n")
    model = {"profile": "ios", "pool": [{"name": "LAB", "network": "192.0.2.0/24"}]}
    with pytest.raises(ConfigError):
        render("iosxe", model)


@pytest.mark.parametrize("platform", ["ios", "iosxe", "iosxe_sdwan", "iosxr"])
def test_example_corpus_and_vectors_are_well_formed(platform):
    root = Path(__file__).parents[2] / "fixtures"
    cases = json.loads((root / "research" / (platform + ".json")).read_text())
    vectors = json.loads((root / "typed" / (platform + ".json")).read_text())
    rows = [r for r in cases if r["feature"] == "dhcp-server"]
    expected = [r for r in vectors if r["id"].startswith("dhcpserver-")]
    assert len(rows) >= 2 and expected
    for row in rows:
        model = project(platform, row["native"])
        assert model and row["source"].startswith("https://www.cisco.com/")
        assert project(platform, render(platform, model)) == model
    for row in expected:
        assert (
            project(platform, row["native"])
            == row["expected"]["opennv-rosetta:device"]["cisco-dhcp"]
        )


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "ip dhcp pool LAB\n host 192.0.2.10 255.255.255.0\n"),
        ("iosxr", "dhcp ipv4\n profile LAB server\n  requested-ip-address-check disable\n !\n"),
    ],
)
def test_unmodeled_commands_in_owned_scope_are_rejected(profile, native):
    with pytest.raises(ConfigError):
        project(profile, native)
