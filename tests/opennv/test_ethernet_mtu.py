"""Separate IOS XR Ethernet frame sizes from routed IP packet limits."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.ethernet_pair import check_ethernet_pair

ROWS = {
    row["id"].removeprefix("iosxr-mtu-"): row["native"]
    for row in json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_bytes())
    if row["id"].startswith("iosxr-mtu-")
}
XR = (Path(__file__).parents[2] / "examples/mtu-iosxr.cfg").read_text()
EOS = (Path(__file__).parents[2] / "examples/mtu-eos.cfg").read_text()


def test_keep_layer_and_family_when_commands_are_reordered():
    model = parse("iosxr", ROWS["main-asymmetric"])
    config = model[ROOT]["interfaces"]["interface"][0]["config"]
    assert config == {
        "name": "TenGigE0/0/0/2",
        "xr-frame-mtu": 9216,
        "xr-ipv4-mtu": 9000,
        "xr-ipv6-mtu": 1500,
    }
    assert translate("iosxr", model) == ROWS["main-asymmetric"]
    lines = ROWS["main-asymmetric"].splitlines()
    assert parse("iosxr", "\n".join([lines[0], *reversed(lines[1:-1]), "!"])) == model
    config["mtu"] = 9216
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("case", ROWS)
def test_exact_packet_and_frame_regression(case):
    native = ROWS[case]
    model = parse("iosxr", native)
    rendered = translate("iosxr", model)
    assert parse("iosxr", rendered) == model
    result = check_device("iosxr", native, readback=rendered)
    assert result.candidate.round_trip and result.comparison in {"identical", "equivalent-model"}
    expected = {
        "ipv4-too-large": "iosxr-ipv4-mtu-exceeds-ethernet-payload",
        "ipv6-too-large": "iosxr-ipv6-mtu-exceeds-ethernet-payload",
        "ipv6-too-small": "iosxr-ethernet-payload-below-ipv6-minimum",
    }
    assert set(result.candidate.issues).intersection(expected.values()) == (
        {expected[case]} if case in expected else set()
    )


@pytest.mark.parametrize(
    "body",
    [
        "mtu 63",
        "ipv4 mtu 67",
        "ipv6 mtu 1279",
        "ipv4 mtu 65536",
        "ipv6 mtu 65536",
        "mtu 65536",
        "mtu 1514\n mtu 1514",
        "ipv6 mtu 1280\n ipv6 mtu 1500",
        "ipv4 mtu 1.5",
        "ipv6 mtu -1",
    ],
)
def test_invalid_commands(body):
    with pytest.raises(ConfigError):
        parse("iosxr", f"interface TenGigE0/0/0/2\n {body}\n!\n")


def test_cross_translation_requires_explicit_unit_selection():
    xr = parse("iosxr", ROWS["main-short"])
    with pytest.raises(ConfigError, match="MTU"):
        translate("iosxe", xr)
    ios = parse("iosxe", "interface GigabitEthernet0/0/0/1\n mtu 1500\n!\n")
    with pytest.raises(ConfigError, match="MTU"):
        translate("iosxr", ios)
    assert "mtu 1500" in translate("iosxe", ios)
    with pytest.raises(ConfigError):
        parse("iosxr", "interface Loopback1\n mtu 1500\n!\n")


@pytest.mark.parametrize("reverse", [True, False])
def test_routed_pair_compares_ip_bytes_in_both_directions(reverse):
    def compare(xr, eos):
        if reverse:
            return check_ethernet_pair("eos", eos, "iosxr", xr)
        return check_ethernet_pair("iosxr", xr, "eos", eos)

    result = compare(XR, EOS)
    assert result.passed_pair_checks and "ipv4-mtu" in result.compared
    assert "iosxr-main-ethernet-header-assumption" in result.reviews
    mismatch = compare(XR.replace("1514", "1500"), EOS)
    assert not mismatch.passed_pair_checks and mismatch.issues == ("ipv4-mtu-mismatch",)
    smaller = XR.replace("1514", "1514\n ipv4 mtu 1492")
    assert compare(smaller, EOS.replace("1500", "1492")).passed_pair_checks
    inconsistent = compare(XR.replace("1514", "1500\n ipv4 mtu 1500"), EOS)
    assert "iosxr-ipv4-mtu-exceeds-ethernet-payload" in inconsistent.issues
    assert not inconsistent.passed_pair_checks
    for candidate in (EOS.replace(" no switchport\n", ""), EOS.replace(" mtu 1500\n", "")):
        assert not compare(XR, candidate).passed_pair_checks


def test_explicit_limits_on_identical_and_unknown_platform_pairs():
    result = check_ethernet_pair("iosxr", XR, "iosxr", XR.replace("1514", "1500"))
    assert not result.passed_pair_checks and result.issues == ("xr-frame-mtu-mismatch",)
    sonic = '{"PORT":{"Ethernet0":{"mtu":"1500","speed":"1000"}}}'
    assert check_ethernet_pair("sonic", sonic, "sonic", sonic).passed_pair_checks
    mismatch = check_ethernet_pair("sonic", sonic, "sonic", sonic.replace("1500", "9000"))
    assert not mismatch.passed_pair_checks and mismatch.issues == ("mtu-mismatch",)
    mixed = check_ethernet_pair("sonic", sonic, "eos", EOS)
    assert (
        not mixed.passed_pair_checks and "mtu-units-or-interface-role-unverified" in mixed.reviews
    )
    oversize = EOS.replace("1500", "9216")
    assert not check_ethernet_pair("eos", oversize, "eos", oversize).passed_pair_checks


def test_dual_stack_checks_both_families_and_never_infers_an_omitted_frame():
    xr = XR.replace("!\n", " ipv6 address 2001:db8::1/64\n ipv6 mtu 1400\n!\n")
    eos = EOS.replace("!\n", " ipv6 address 2001:db8::2/64\n!\n")
    result = check_ethernet_pair("iosxr", xr, "eos", eos)
    assert set(result.compared) >= {"ipv4-mtu", "ipv6-mtu"}
    assert result.issues == ("ipv6-mtu-mismatch",)
    explicit = xr.replace(" mtu 1514\n", "").replace("ipv6 mtu 1400", "ipv6 mtu 1500")
    partial = check_ethernet_pair("eos", eos, "iosxr", explicit)
    assert not partial.passed_pair_checks and "ipv4-mtu" not in partial.compared
    assert "mtu-scope-not-explicit-on-both" in partial.reviews


def test_a_physical_member_alone_cannot_qualify_the_bundle():
    member = '{"PORT":{"Ethernet0":{"speed":"1000","mtu":"1500"}},"PORTCHANNEL_MEMBER":{"PortChannel1|Ethernet0":{}}}'
    result = check_ethernet_pair("sonic", member, "sonic", member)
    assert not result.passed_pair_checks and "aggregate-mtu-review-required" in result.reviews
