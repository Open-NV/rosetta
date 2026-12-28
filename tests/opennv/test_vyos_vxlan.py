"""Strict isolated tests for the VyOS VXLAN and EVPN projection."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_paths import require_valid
from opennv_rosetta.vyos_vxlan import Projection, render, validate

ROOT = Path(__file__).parents[2]


def project(text):
    p = Projection("vyos")
    for statement in inspect("vyos", text).statements:
        p.consume(statement)
    return p.data()


CASES = [
    case
    for case in json.loads((ROOT / "fixtures/research/vyos.json").read_text())
    if case["id"]
    in {
        "vyos-vxlan",
        "vyos-bgp-evpn-headend-replication",
        "vyos-evpn-bgp-vni-route-target",
        "vyos-evpn-multihoming-uplink-tracking",
        "vyos-vxlan-svd-evpn-vni",
        "vyos-vxlan-unicast-dual-stack-address",
        "vyos-vxlan-multicast-group",
        "vyos-evpn-vni-route-targets",
        "vyos-evpn-head-end-replication",
        "vyos-evpn-ethernet-uplink",
    }
]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_sourced_examples_pass_pinned_path_and_typed_roundtrip(case):
    require_valid(case["native"])
    data = project(case["native"])
    assert data is not None
    assert project(render("vyos", data)) == data


def test_svd_bridge_evpn_and_local_vni_keep_separate_scopes():
    source = (
        "set interfaces vxlan vxlan10 parameters external\n"
        "set interfaces vxlan vxlan10 source-address 192.0.2.2\n"
        "set interfaces vxlan vxlan10 vlan-to-vni 110 vni 10110\n"
        "set interfaces bridge br110 member interface vxlan10\n"
        "set interfaces ethernet eth1 evpn uplink\n"
        "set protocols bgp address-family l2vpn-evpn vni 10110 rd 192.0.2.10:10110\n"
        "set protocols bgp address-family l2vpn-evpn vni 10110 route-target import 64512:10110\n"
        "set protocols bgp address-family l2vpn-evpn vni 10110 route-target export 64512:10110\n"
    )
    data = project(source)
    assert data["vxlan"][0]["vlan-to-vni"] == [{"vlan": 110, "vni": 10110}]
    assert data["evpn"]["vni"][0]["id"] == 10110
    assert data["bridge"][0]["member"] == ["vxlan10"]
    assert data["uplink"] == ["eth1"]
    assert project(render("vyos", data)) == data


def test_multicast_and_repeated_unicast_remotes_are_preserved():
    data = project(
        "set interfaces vxlan vxlan20 vni 10220\n"
        "set interfaces vxlan vxlan20 source-interface eth0\n"
        "set interfaces vxlan vxlan20 remote 192.0.2.21\n"
        "set interfaces vxlan vxlan20 remote 198.51.100.21\n"
        "set interfaces vxlan vxlan22 group 239.0.0.220\n"
    )
    assert set(data["vxlan"][0]["remote"]) == {"192.0.2.21", "198.51.100.21"}
    assert data["vxlan"][1]["group"] == "239.0.0.220"
    assert project(render("vyos", data)) == data


@pytest.mark.parametrize(
    "text",
    [
        "set interfaces vxlan vxlan0 vni 0\n",
        "set interfaces vxlan vxlan0 vni 16777216\n",
        "set interfaces vxlan vxlan0 vni 01\n",
        "set interfaces vxlan vxlan0 remote 239.0.0.1\n",
        "set interfaces vxlan vxlan0 group 192.0.2.1\n",
        "set interfaces vxlan vxlan0 parameters external unexpected\n",
        "set interfaces vxlan vxlan0 vlan-to-vni 4095 vni 12\n",
        "set interfaces bridge br0 member interface vxlan0\nset interfaces bridge br0 member interface vxlan0\n",
        "set protocols bgp address-family l2vpn-evpn vni 10 rd 192.0.2.1:10\n",
        "set protocols bgp address-family l2vpn-evpn vni 10 route-target import 64512:10\n",
        "set protocols bgp address-family l2vpn-evpn unsupported yes\n",
        "set interfaces ethernet eth0 evpn uplink extra\n",
    ],
)
def test_malformed_or_incomplete_native_fails_closed(text):
    with pytest.raises(ConfigError):
        project(text)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "eos", "vxlan": []},
        {"profile": "vyos", "vxlan": [{"name": "vxlan1", "vni": True}]},
        {"profile": "vyos", "vxlan": [{"name": "vxlan1", "vni": 16777216}]},
        {"profile": "vyos", "evpn": {"vni": [{"id": 10, "rd": "192.0.2.1:10"}]}},
        {"profile": "vyos", "vxlan": [{"name": "vxlan1", "remote": ["192.0.2.1", "192.0.2.1"]}]},
        {"profile": "vyos", "bridge": [{"name": "br0", "member": ["vxlan0", "vxlan0"]}]},
    ],
)
def test_invalid_typed_data_fails_closed(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_bgp_system_as_is_not_consumed():
    data = project("set protocols bgp system-as 64512\n")
    assert data is None


def test_non_vxlan_bridge_settings_remain_for_generic_parser():
    data = project("set interfaces bridge br110 address 203.0.113.1/24\n")
    assert data is None


def test_ethernet_and_bond_snooping_members_are_left_to_bridge_profile():
    for name in ("eth0", "bond0"):
        assert project(f"set interfaces bridge br0 member interface {name}\n") is None
