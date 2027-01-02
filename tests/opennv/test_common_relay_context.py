"""Keep short DHCP relay examples behind their required native context."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]


def fixture(platform, case_id):
    rows = json.loads((BASE / f"fixtures/research/{platform}.json").read_text())
    return next(row["native"] for row in rows if row["id"] == case_id)


XR_BAD = fixture("iosxr", "iosxr-dhcpv4-relay-profile")
EDGE_BAD = fixture("iosxe_sdwan", "iosxe-sdwan-service-dhcp-relay")
XR = """dhcp ipv4
 profile LAB-RELAY relay
  helper-address vrf default 192.0.2.20
 interface TenGigE0/0/0/6 relay profile LAB-RELAY
"""
EDGE = """interface GigabitEthernet3
 vrf forwarding 10
 ip helper-address 10.10.10.53
"""


def round_trip(platform, native):
    model = parse(platform, native)
    rendered = translate(platform, model)
    assert parse(platform, rendered) == model
    return model


def test_short_research_examples_are_intentional_rejections():
    with pytest.raises(ConfigError):
        parse("iosxr", XR_BAD)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", EDGE_BAD)


def test_iosxr_binding_must_live_under_dhcp_ipv4():
    model = round_trip("iosxr", XR)
    row = model[ROOT]["dhcp-relay"]["relay"][0]
    assert row["interface"] == "TenGigE0/0/0/6"
    assert row["helpers"][0]["address"] == "192.0.2.20"
    assert "LAB-RELAY" in translate("iosxr", model)


def test_cedge_relay_keeps_its_service_vpn():
    model = round_trip("iosxe_sdwan", EDGE)
    row = model[ROOT]["dhcp-relay"]["relay"][0]
    assert (row["interface"], row["interface-vrf"]) == ("GigabitEthernet3", "10")
    assert row["servers"] == ["10.10.10.53"]


@pytest.mark.parametrize(
    "platform,native,changed",
    [
        ("iosxr", XR, XR.replace("192.0.2.20", "192.0.2.21")),
        ("iosxr", XR, XR.replace("TenGigE0/0/0/6", "TenGigE0/0/0/7")),
        ("iosxe_sdwan", EDGE, EDGE.replace("vrf forwarding 10", "vrf forwarding 20")),
    ],
)
def test_device_comparison_reports_context_changes_without_values(platform, native, changed):
    report = check_device(platform, native, readback=changed)
    assert report.comparison == "different"
    assert report.changed_fields
    assert all(
        "192.0.2." not in field and "10.10.10." not in field for field in report.changed_fields
    )


@pytest.mark.parametrize(
    "profile,case_id,first,second",
    [
        ("iosxr", "iosxr-dhcp-two-profile-bindings", "LAB-EAST", "LAB-WEST"),
        ("iosxe_sdwan", "iosxe-sdwan-dhcp-overlapping-vpns", "10.10.10.53", "10.10.10.54"),
    ],
)
def test_exchanging_two_valid_bindings_changes_which_sites_get_service(
    profile, case_id, first, second
):
    native = fixture(profile, case_id)
    model = round_trip(profile, native)
    assert not check_references(model)
    a, b = model[ROOT]["dhcp-relay"]["relay"]
    if profile == "iosxr":
        assert (a["interface"], a["helpers"][0]["address"]) == ("TenGigE0/0/0/6", "192.0.2.20")
        assert (b["interface"], b["helpers"][0]["address"]) == ("TenGigE0/0/0/7", "192.0.2.21")
        first, second = "relay profile " + first, "relay profile " + second
    else:
        assert (a["interface-vrf"], a["servers"]) == ("10", [first])
        assert (b["interface-vrf"], b["servers"]) == ("20", [second])
    swapped = native.replace(first, "TEMP").replace(second, first).replace("TEMP", second)
    assert not check_references(round_trip(profile, swapped))
    result = check_device(profile, native, readback=swapped)
    assert result.comparison == "different"
    assert result.changed_fields
