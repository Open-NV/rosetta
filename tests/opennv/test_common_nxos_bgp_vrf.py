"""Check the actual hierarchy and rejection boundaries of the saved Nexus inputs."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
CASES = {
    row["id"].removeprefix("nxos-bgp-vrf-"): row["native"]
    for row in json.loads((BASE / "fixtures/research/nxos.json").read_text())
    if row["id"].startswith("nxos-bgp-vrf-")
}
SIMPLE = CASES["inline-as"]
LOOPBACK = CASES["source-loopback"]


def instance(model):
    (vrf,) = model[ROOT]["routing"]["bgp"]["vpn-instance"]
    return vrf


@pytest.mark.parametrize("name", CASES)
def test_native_round_trip_and_missing_context(name):
    native = CASES[name]
    model = parse("nxos", native)
    output = translate("nxos", model)
    assert parse("nxos", output) == model
    report = check_device("nxos", native, readback=output)
    if name == "neighbor":
        # The original research fragment deliberately lacks a VRF definition.
        assert [ref.code for ref in report.candidate.unresolved] == ["vpn-bgp-vrf"]
        assert "vrf context" not in output
        with pytest.raises(ConfigError, match="network instance"):
            to_openconfig(parse("nxos", native.removeprefix("feature bgp\n")), platform="nxos")
    else:
        assert report.passed_offline_checks


def test_two_families_keep_independent_limits_and_networks():
    native = CASES["dual-unicast"].removeprefix("feature bgp\n")
    model = parse("nxos", native)
    vrf = instance(model)
    assert vrf["afi-safi"] == [
        {"name": "ipv4-unicast", "network": ["203.0.113.0/24"]},
        {"name": "ipv6-unicast", "network": ["2001:db8:120::/48"]},
    ]
    (peer,) = vrf["neighbor"]
    assert peer["address"] == "192.0.2.2"
    v4, v6 = [row["config"] for row in peer["neighbor-afi-safi"]]
    assert (v4["send-community"], v6["send-community"]) == ("bare", "extended")
    assert v4["peer-controls"] == {
        "profile": "nxos",
        "maximum-prefix": 500,
        "threshold-percent": 75,
        "warning-only": True,
    }
    assert v6["peer-controls"] == {
        "profile": "nxos",
        "maximum-prefix": 100,
        "threshold-percent": 80,
        "restart-minutes": 10,
    }
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="nxos")


def test_multihop_and_source_must_stay_in_the_right_vrf():
    (peer,) = instance(parse("nxos", LOOPBACK))["neighbor"]
    assert peer["config"] == {
        "remote-as": 64513,
        "update-source": "Loopback11",
        "description": "Routed partner",
        "keepalive": 20,
        "hold-time": 60,
        "ebgp-multihop": 3,
    }
    moved = "vrf context BLUE\n" + LOOPBACK.replace("vrf member RED", "vrf member BLUE")
    assert "nxos-bgp-neighbor-source-vrf-mismatch" in check_device("nxos", moved).candidate.issues
    missing = LOOPBACK.replace("update-source loopback 11", "update-source Loopback12")
    assert [r.code for r in check_references(parse("nxos", missing))] == ["bgp-source-interface"]


def test_missing_vrf_settings_do_not_inherit_from_another_table():
    native = (
        CASES["ipv6-peer"]
        .replace("  router-id 192.0.2.12\n", "")
        .replace("  address-family ipv6 unicast\n", "", 1)
        .replace(" vrf BLUE\n", " router-id 192.0.2.1\n address-family ipv6 unicast\n vrf BLUE\n")
    )
    report = check_device("nxos", native)
    assert {
        "nxos-bgp-ipv6-vrf-router-id-review-required",
        "nxos-bgp-vrf-family-unconfirmed",
    } <= set(report.candidate.issues)


@pytest.mark.parametrize(
    "change",
    [
        ("remote-as 64514", "remote-as 64515"),
        ("route-map TO-PARTNER in", "route-map FROM-PARTNER in"),
        ("router-id 192.0.2.103", "router-id 192.0.2.104"),
    ],
)
def test_changed_peer_policy_or_router_id_cannot_pass_readback_or_implicit_merge(change):
    native = CASES["paired-policies"]
    changed = native.replace(*change)
    result = check_device("nxos", native, readback=changed)
    assert result.comparison == "different" and result.changed_fields
    with pytest.raises(ConfigError):
        merge(parse("nxos", changed), parse("nxos", native))


def test_a_missing_policy_is_reported_even_if_the_other_vrf_is_complete():
    native = CASES["paired-policies"].replace("route-map TO-PARTNER in", "route-map MISSING in")
    assert [r.code for r in check_references(parse("nxos", native))] == ["bgp-route-map"]


@pytest.mark.parametrize("name", ["ipv6-peer", "reflection"])
def test_single_named_vrf_openconfig_preserves_prefix_limit_or_client_role(name):
    native = CASES[name].removeprefix("feature bgp\n")
    model = parse("nxos", native)
    data = to_openconfig(model, platform="nxos")
    assert from_openconfig(data, platform="nxos") == model


@pytest.mark.parametrize(
    "invalid",
    [
        SIMPLE.replace("RED", "default"),
        SIMPLE.replace(" remote-as 64513", ""),
        SIMPLE.replace(" remote-as 64513", " remote-as 64513\n   remote-as 64514"),
        SIMPLE.replace("   address-family ipv4 unicast\n", ""),
        SIMPLE + "  neighbor 192.0.2.2 remote-as 64514\n   address-family ipv4 unicast\n",
        SIMPLE + "   address-family ipv4 unicast\n",
        SIMPLE + "    route-map LAB in\n    route-map OTHER in\n",
        SIMPLE + "    route-reflector-client\n",
        SIMPLE + "    route-policy LAB in\n",
        SIMPLE + "  route-map LAB in\n",
        SIMPLE + "  address-family vpnv4 unicast\n",
        SIMPLE + "  address-family ipv6 unicast\n   network 192.0.2.0/24\n",
        SIMPLE + " vrf RED\n  address-family ipv6 unicast\n",
        LOOPBACK.replace("loopback 11", "loopback 1024"),
        LOOPBACK.replace("loopback 11", "Ethernet1"),
        LOOPBACK.replace("loopback 11", "Vlan0"),
    ],
)
def test_reject_ambiguous_unscoped_or_incomplete_input(invalid):
    with pytest.raises(ConfigError):
        parse("nxos", invalid)


@pytest.mark.parametrize(
    "field,value",
    [
        ("activate", False),
        ("route-policy-in", "XR-IN"),
        ("peer-controls", {"profile": "iosxr", "maximum-prefix": 22}),
    ],
)
def test_structured_input_cannot_add_foreign_family_settings(field, value):
    model = parse("nxos", SIMPLE)
    peer = instance(model)["neighbor"][0]
    peer["neighbor-afi-safi"][0]["config"][field] = value
    with pytest.raises(ConfigError):
        validate(model)
