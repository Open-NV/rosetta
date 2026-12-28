"""Closed-world references across the multicast, RIP, console and QoS extensions."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse
from opennv_rosetta.references import check_references


def codes(candidate):
    return [(issue.code, issue.item) for issue in check_references(candidate)]


def test_rip_process_checks_vrf_interface_passive_interface_and_route_map():
    candidate = parse(
        "nxos",
        """feature rip
router rip LAB
 address-family ipv4 unicast
  redistribute static route-map MISSING
interface Ethernet1/1
 ip router rip LAB
 ip rip passive-interface
""",
    )
    # The interface is declared by the main interface parser. The unresolved
    # route-map remains a closed-world issue until a route map is in this candidate.
    assert codes(candidate) == [("rip-route-map", 1)]
    candidate[ROOT]["interfaces"]["interface"] = []
    assert codes(candidate) == [("rip-interface", 1), ("rip-route-map", 1)]


def test_rip_vrf_reference_must_exist_in_network_instances():
    candidate = parse(
        "iosxe_sdwan",
        "router rip\n address-family ipv4 vrf 10\n  network 198.51.100.0\n exit-address-family\n",
    )
    assert codes(candidate) == [("rip-vrf", 2)]
    resolved = parse(
        "iosxe_sdwan",
        "vrf definition 10\n!\nrouter rip\n address-family ipv4 vrf 10\n  network 198.51.100.0\n exit-address-family\n",
    )
    assert codes(resolved) == []


def test_console_access_class_requires_same_profile_ipv4_acl():
    unresolved = parse("ios", "line vty 0 4\n access-class MGMT in\n")
    assert codes(unresolved) == [("console-access-class", 1)]
    resolved = parse(
        "ios",
        "ip access-list standard MGMT\n permit 192.0.2.0 0.0.0.255\nline vty 0 4\n access-class MGMT in\n",
    )
    assert codes(resolved) == []
    wrong_profile = parse(
        "ios",
        "ip access-list standard MGMT\n permit any\nline vty 0 4\n access-class MGMT in\n",
    )
    wrong_profile[ROOT]["access-lists"]["cli-acl"][0]["platform"] = "iosxe"
    assert codes(wrong_profile) == [("console-access-class", 1)]


def test_multicast_requires_base_interface_and_declared_vrf():
    candidate = parse(
        "iosxe",
        "ip multicast-routing vrf BLUE\ninterface GigabitEthernet0/0/0\n ip pim sparse-mode\n",
    )
    assert codes(candidate) == [("multicast-vrf", 1)]
    # A multicast link item is not itself an interface definition.
    candidate[ROOT]["interfaces"]["interface"] = []
    assert codes(candidate) == [("multicast-interface", 2), ("multicast-vrf", 1)]


def test_multicast_group_list_requires_same_profile_ipv4_standard_acl():
    standard = parse(
        "ios",
        """ip access-list standard GROUPS
 permit 239.1.1.0 0.0.0.255
ip pim rp-address 192.0.2.1 GROUPS
""",
    )
    assert codes(standard) == []
    extended = parse(
        "ios",
        """ip access-list extended GROUPS
 permit ip any any
ip pim rp-address 192.0.2.1 GROUPS
""",
    )
    assert codes(extended) == [("multicast-group-acl", 1)]


def test_snooping_vlan_and_snooping_profile_bindings_are_checked():
    candidate = parse("nxos", "vlan configuration 120\n ip igmp snooping\n")
    assert codes(candidate) == [("snooping-vlan", 1)]
    resolved_vlan = parse("nxos", "vlan 120\nvlan configuration 120\n ip igmp snooping\n")
    assert codes(resolved_vlan) == []
    candidate = parse(
        "iosxr",
        """igmp snooping profile LAB
 minimum-version 2
l2vpn
 bridge group BG
  bridge-domain BD
   igmp snooping profile MISSING
""",
    )
    assert codes(candidate) == [("snooping-profile", 1)]
    resolved_profile = parse(
        "iosxr",
        """igmp snooping profile LAB
 minimum-version 2
l2vpn
 bridge group BG
  bridge-domain BD
   igmp snooping profile LAB
""",
    )
    assert codes(resolved_profile) == []


def test_qos_acl_match_checks_acl_identity_and_named_kind():
    unresolved = parse(
        "ios",
        "class-map C\n match access-group name ACL-NO\n",
    )
    assert codes(unresolved) == [("qos-class-acl", 1)]
    resolved = parse(
        "ios",
        """ip access-list extended ACL-YES
 permit ip any any
class-map C
 match access-group name ACL-YES
""",
    )
    assert codes(resolved) == []
    numbered_match = parse(
        "ios",
        """access-list 10 permit 192.0.2.0 0.0.0.255
class-map C
 match access-group 10
""",
    )
    assert codes(numbered_match) == []
    resolved = parse(
        "ios",
        """access-list 10 permit 192.0.2.0 0.0.0.255
class-map C
 match access-group name 10
""",
    )
    assert codes(resolved) == [("qos-class-acl", 1)]


def test_qos_policy_class_and_binding_references_are_checked():
    candidate = parse(
        "ios",
        """policy-map P
 class UNDECLARED
  set dscp ef
interface GigabitEthernet1
 service-policy input MISSING
""",
    )
    assert codes(candidate) == [("qos-policy-class-map", 1), ("qos-service-policy", 1)]
    resolved = parse(
        "ios",
        """class-map C
 match dscp ef
policy-map P
 class C
  set dscp ef
interface GigabitEthernet1
 service-policy input P
""",
    )
    assert codes(resolved) == []
    resolved[ROOT]["interfaces"]["interface"] = []
    assert codes(resolved) == [("qos-interface", 1)]


def test_nxos_rip_route_map_resolves_only_from_routing_policy():
    unresolved_feature = parse(
        "nxos",
        "router rip LAB\n address-family ipv4 unicast\n  distance 120\n",
    )
    assert codes(unresolved_feature) == [("rip-nxos-feature", 1)]
    candidate = parse(
        "nxos",
        """feature rip
route-map LAB permit 10
router rip LAB
 address-family ipv4 unicast
  redistribute static route-map LAB
""",
    )
    assert codes(candidate) == []


def test_msdp_originator_id_and_nxos_feature_references():
    unresolved = parse("nxos", "ip msdp originator-id loopback0\n")
    assert codes(unresolved) == [("msdp-nxos-feature", 1), ("multicast-interface", 1)]
    resolved = parse(
        "nxos",
        "feature msdp\ninterface loopback0\n ip address 192.0.2.1/32\nip msdp originator-id loopback0\n",
    )
    assert codes(resolved) == []
    xr_unresolved = parse("iosxr", "router msdp\n originator-id Loopback0\n")
    assert codes(xr_unresolved) == [("multicast-interface", 1)]
    xr_resolved = parse(
        "iosxr",
        "interface Loopback0\n ipv4 address 192.0.2.1/32\nrouter msdp\n originator-id Loopback0\n",
    )
    assert codes(xr_resolved) == []


def test_iosxr_ssm_and_candidate_rp_use_extended_ipv4_acls():
    fixtures = json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text())
    relevant = [
        row
        for row in fixtures
        if row["id"] in {"iosxr-multicast-routing-ssm-range", "iosxr-pim-rp-bsr-candidate"}
    ]
    assert len(relevant) == 2
    for row in relevant:
        candidate = parse("iosxr", row["native"])
        assert not any(issue.code == "multicast-group-acl" for issue in check_references(candidate))
    candidate = parse("iosxr", relevant[0]["native"])
    acl = candidate[ROOT]["access-lists"]["cli-acl"][0]
    acl["type"] = "standard"
    entry = acl["access-entry"][0]
    entry.pop("protocol")
    entry.pop("destination")
    entry["source"] = {"address": "232.10.0.0", "wildcard": "0.0.0.255"}
    assert any(issue.code == "multicast-group-acl" for issue in check_references(candidate))


def test_qos_binding_must_include_a_policy_type():
    candidate = parse(
        "ios",
        """policy-map P
 class class-default
  set dscp ef
interface GigabitEthernet1
 service-policy input P
""",
    )
    del candidate[ROOT]["qos"]["qos-service-policy-binding"][0]["policy-type"]
    with pytest.raises(ConfigError, match="YANG data"):
        check_references(candidate)
