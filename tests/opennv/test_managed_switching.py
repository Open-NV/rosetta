import json
from pathlib import Path

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import normalized, translate

PROFILE = "iosxe_sdwan"
REVIEW = "sdwan-lan-switching-manager-preview-and-topology-review-required"
FIXTURES = Path(__file__).parents[2] / "fixtures"
IDS = {
    "iosxe-sdwan-vrf-interface-svi",
    "iosxe-sdwan-lacp-passive",
    "iosxe-sdwan-switch-trunk",
    "iosxe-sdwan-sw-rapid-pvst",
    "iosxe-sdwan-sw-edge",
    "iosxe-sdwan-sw-lacp",
    "iosxe-sdwan-sw-svi",
    "iosxe-sdwan-sw-age",
}
CASES = [
    case
    for collection in ("research", "hardware")
    for case in json.loads((FIXTURES / collection / "iosxe_sdwan.json").read_text())
    if case["id"] in IDS
]
FULL = """lacp system-priority 0
spanning-tree mode rapid-pvst
mac address-table aging-time 1000000
vlan 120
 name LAB_USERS
!
interface GigabitEthernet 0/1/2
 no ip address
 lacp port-priority 65535
 channel-group 128 mode passive
!
interface Port-channel 128
 switchport mode trunk
 switchport trunk native vlan 120
 switchport trunk allowed vlan 120,125-130
 spanning-tree bpduguard enable
 spanning-tree guard root
!
interface Vlan 120
 ip address 192.0.2.1 255.255.255.0
"""


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_qualified_existing_fragments(case):
    candidate = parse(PROFILE, case["native"])
    output = translate(PROFILE, candidate)
    assert normalized(parse(PROFILE, output)) == normalized(candidate)
    assert REVIEW in check_device(PROFILE, case["native"]).candidate.issues
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


def test_qualified_combination_preserves_settings():
    candidate = parse(PROFILE, FULL)
    device = candidate[ROOT]
    assert device["system"]["config"]["managed-switching"] == {
        "profile": PROFILE,
        "lacp-system-priority": 0,
        "spanning-tree-mode": "rapid-pvst",
        "mac-aging-time": 1000000,
    }
    member, aggregate, _ = device["interfaces"]["interface"]
    assert member["config"]["channel-group"] == {"id": 128, "mode": "passive"}
    assert member["config"]["managed-switching"]["ipv4-unassigned"] is True
    assert member["config"]["managed-switching"]["lacp-port-priority"] == 65535
    assert aggregate["config"]["managed-switching"]["root-guard"] is True
    assert aggregate["config"]["managed-switching"]["bpdu-guard"] is True
    assert aggregate["config"]["trunk-allowed"] == "120,125-130"
    output = translate(PROFILE, candidate)
    assert normalized(parse(PROFILE, output)) == normalized(candidate)


@pytest.mark.parametrize(
    "native",
    [
        "spanning-tree mode mst",
        "lacp system-priority 65536",
        "mac address-table aging-time 0",
        "mac address-table aging-time 1000001",
        "interface GigabitEthernet0/1/2\n channel-group 129 mode active",
        "interface GigabitEthernet0/1/2\n channel-group 1 mode on",
        "interface GigabitEthernet0/1/2\n channel-group 1 mode auto",
        "interface GigabitEthernet0/1/2\n lacp port-priority 65535",
        "interface GigabitEthernet0/1/2\n lacp port-priority 65536\n channel-group 1 mode active",
        "interface GigabitEthernet0/1/2\n spanning-tree guard loop",
        "interface GigabitEthernet0/1/2\n spanning-tree bpduguard disable",
        "interface GigabitEthernet0/1/2\n switchport trunk allowed vlan add 123",
        "interface GigabitEthernet0/1/2\n ip address 192.0.2.1 255.255.255.0\n channel-group 1 mode active",
        "interface GigabitEthernet0/1/2\n vrf forwarding 10\n channel-group 1 mode active\n no ip address",
        "interface GigabitEthernet0/1/2\n ip ospf 1 area 0\n channel-group 1 mode active",
        "interface Loopback1\n channel-group 1 mode active",
        "interface GigabitEthernet0/1/2\n spanning-tree guard root\n ip address 192.0.2.1 255.255.255.0",
        "interface GigabitEthernet0/1/2\n spanning-tree guard root\n ip ospf 1 area 0",
        "interface GigabitEthernet0/1/2\n spanning-tree bpduguard enable\n vrf forwarding 10",
        "vlan 4095",
        "interface Vlan4095\n ip address 192.0.2.1 255.255.255.0",
        "interface Vlan 4095\n ip address 192.0.2.1 255.255.255.0",
        "interface Vlan0\n ip address 192.0.2.1 255.255.255.0",
    ],
)
def test_invalid_or_unqualified_settings(native):
    with pytest.raises(ConfigError):
        parse(PROFILE, native + "\n")


def test_autonomous_switching_intent_cannot_be_rebound_implicitly():
    candidate = parse("iosxe", "interface GigabitEthernet0/1/2\n channel-group 1 mode active\n")
    with pytest.raises(ConfigError):
        translate(PROFILE, candidate)


@pytest.mark.parametrize("header", ["interface Vlan4094", "interface Vlan 4094"])
def test_managed_svi_upper_bound_roundtrip(header):
    candidate = parse(PROFILE, header + "\n ip address 192.0.2.1 255.255.255.0\n")
    assert candidate[ROOT]["interfaces"]["interface"][0]["name"] == "Vlan4094"
    assert normalized(parse(PROFILE, translate(PROFILE, candidate))) == normalized(candidate)


def test_routed_lacp_member_without_routed_attachment():
    candidate = parse(
        PROFILE,
        "interface GigabitEthernet0/1/2\n no switchport\n no ip address\n channel-group 1 mode active\n",
    )
    assert normalized(parse(PROFILE, translate(PROFILE, candidate))) == normalized(candidate)
