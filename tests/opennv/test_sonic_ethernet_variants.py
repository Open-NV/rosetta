"""Offline coverage for SONiC's currently untried basic CONFIG_DB variants."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.sonic_forwarding import parse_forwarding_sysctls, render_forwarding_sysctls

ROOT_DIR = Path(__file__).parents[2]
FIXTURES = {
    case["id"]: case for case in json.loads((ROOT_DIR / "fixtures/typed/sonic.json").read_text())
}


def project(case_id):
    candidate = parse("sonic", FIXTURES[case_id]["native"])
    return candidate[ROOT]


@pytest.mark.parametrize(
    ("case_id", "hostname"),
    [
        ("hostname-edge-01", "edge-01"),
        ("hostname-SITE2", "SITE2"),
        ("hostname-a9", "a9"),
    ],
)
def test_hostname_table_variant_has_expected_typed_value(case_id, hostname):
    assert project(case_id)["system"]["config"]["hostname"] == hostname


def test_ethernet_identity_variant_preserves_independent_port_fields():
    iface = project("lanes-dual")["interfaces"]["interface"][0]
    assert iface["name"] == "Ethernet0"
    assert iface["config"]["name"] == "Ethernet0"
    assert iface["config"]["port-index"] == 0
    assert iface["config"]["alias"] == "Eth1/1"
    assert iface["config"]["lanes"] == "0,1"
    assert iface["config"]["speed-mbps"] == 50000


@pytest.mark.parametrize(
    ("case_id", "vlan_id", "name"),
    [("vlan-10", 10, "LAB_10"), ("vlan-110", 110, "LAB_110"), ("vlan-4094", 4094, "LAB_4094")],
)
def test_vlan_database_identity_and_alias(case_id, vlan_id, name):
    row = project(case_id)["vlans"]["vlan"][0]
    assert row["vlan-id"] == vlan_id
    assert row["config"]["vlan-id"] == vlan_id
    assert row["config"]["name"] == name


@pytest.mark.parametrize(
    ("case_id", "enabled"), [("vlan-state-True", True), ("vlan-state-False", False)]
)
def test_vlan_admin_state_preserves_explicit_boolean(case_id, enabled):
    row = project(case_id)["vlans"]["vlan"][0]
    assert row["vlan-id"] == 4094
    assert row["config"]["enabled"] is enabled


@pytest.mark.parametrize(
    ("case_id", "mode"),
    [
        ("membership-tagged", "tagged"),
        ("membership-untagged", "untagged"),
        ("membership-priority_tagged", "priority_tagged"),
    ],
)
def test_vlan_member_tagging_variants(case_id, mode):
    row = project(case_id)["vlans"]["member"][0]
    assert row["vlan-id"] == 20
    assert row["interface"] == "Ethernet0"
    assert row["tagging-mode"] == mode


@pytest.mark.parametrize(
    ("case_id", "ifname", "address"),
    [
        ("address-24", "Ethernet0", "192.0.2.1/24"),
        ("address-31", "Ethernet0", "198.51.100.0/31"),
        ("address-32", "Ethernet0", "203.0.113.8/32"),
        ("logical-0-v4", "Vlan23", "192.0.2.1/31"),
        ("logical-1-v4", "PortChannel0001", "192.0.2.1/31"),
        ("logical-2-v4", "Ethernet8.4094", "192.0.2.1/31"),
        ("logical-3-v4", "PortChannel1.123", "192.0.2.1/31"),
    ],
)
def test_ipv4_address_key_and_value_variants(case_id, ifname, address):
    row = project(case_id)["interfaces"]["interface"][0]
    assert row["name"] == ifname
    assert row["config"]["name"] == ifname
    assert row["config"]["address"] == [address]


@pytest.mark.parametrize("case_id,enabled", [("discovery-1", True), ("discovery-0", False)])
def test_lldp_discovery_is_config_and_not_an_icmp_probe(case_id, enabled):
    assert project(case_id)["system"]["config"]["lldp-enabled"] is enabled


@pytest.mark.parametrize(
    ("case_id", "neighbor", "ttl", "description", "keepalive", "hold_time"),
    [
        ("multihop-1", "192.0.2.18", 2, "TRANSIT LAB 1", 30, 90),
        ("multihop-2", "2001:db8:20::2", 8, "TRANSIT LAB 2", 20, 60),
        ("multihop-3", "203.0.113.2", 255, "TRANSIT LAB 3", 60, 180),
    ],
)
def test_bgp_ebgp_multihop_session_variants(
    case_id, neighbor, ttl, description, keepalive, hold_time
):
    bgp = project(case_id)["routing"]["bgp"]
    assert bgp["config"]["local-as"] == 64512
    peer = next(row for row in bgp["neighbor"] if row["address"] == neighbor)
    assert peer["config"]["remote-as"] == 64513
    assert peer["config"]["ebgp-multihop"] == ttl
    assert peer["config"]["description"] == description
    assert peer["config"]["keepalive"] == keepalive
    assert peer["config"]["hold-time"] == hold_time


def test_interface_and_bgp_variants_round_trip_as_config_db():
    for case_id in (
        "lanes-dual",
        "membership-tagged",
        "vlan-4094",
        "address-31",
        "logical-1-v4",
        "multihop-2",
    ):
        candidate = parse("sonic", FIXTURES[case_id]["native"])
        assert candidate == FIXTURES[case_id]["expected"]
        assert parse("sonic", translate("sonic", candidate)) == candidate


def test_icmp_redirect_sysctl_is_host_scope_not_config_db():
    raw = json.loads((ROOT_DIR / "fixtures/host/sonic/redirects.json").read_text())
    settings = parse_forwarding_sysctls(raw["contents"])
    assert [(item.key, item.enabled) for item in settings.settings] == [
        ("net.ipv4.conf.all.send_redirects", False)
    ]
    assert render_forwarding_sysctls(settings) == "net.ipv4.conf.all.send_redirects=0\n"
    assert raw["format"] == "sonic-host-forwarding-sysctl-fragment"


def test_icmp_echo_and_traceroute_are_not_typed_config_db_rows():
    config_db_tables = set(json.loads(FIXTURES["discovery-1"]["native"]))
    assert config_db_tables == {"LLDP"}
    assert not {"PING", "TRACEROUTE", "ICMP"} & config_db_tables
