"""Offline regression boundaries for static VyOS Ethernet protections."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.model import ROOT
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_bridge_filter import Projection

ROOT_DIR = Path(__file__).parents[2]
FIXTURE = ROOT_DIR / "fixtures/supplements/vyos-ethernet-protection.json"


def _fixture() -> dict:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert data["id"] == "vyos-static-ethernet-protection-boundaries"
    assert data["profile"] == "vyos"
    assert data["schema_revision"] == "879ddc3b32f6bc39e50c897b29afe77f919a80dd"
    return data


def test_supplement_public_round_trip_keeps_bridge_firewall_and_vpp_scopes_separate():
    native = _fixture()["native"]
    model = parse("vyos", native)
    assert parse("vyos", translate("vyos", model)) == model
    root = model[ROOT]
    bridge = next(
        row["config"]["vyos-bridge"]
        for row in root["interfaces"]["interface"]
        if row["name"] == "br10"
    )
    members = {row["interface"]: row for row in bridge["bridge-member"]}
    assert members["eth0"]["isolated"] is True
    assert members["eth0"].get("disable-learning") is None
    assert members["eth1"]["disable-learning"] is True
    assert members["eth1"].get("isolated") is None
    assert root["vyos-bridge-filter"]["filter-set"][0]["hook"] == "forward"
    rules = root["vyos-bridge-filter"]["filter-set"][0]["bridge-rule"]
    assert rules[0]["source-mac-address"] == "02:00:00:00:10:10"
    assert rules[3]["destination-mac-address"] == "02:00:00:00:10:20"
    assert root["vyos-vpp"] == {"profile": "vyos", "mac-limit": 65536}
    assert set(root) >= {"interfaces", "vyos-bridge-filter", "vyos-vpp"}


def test_supplement_readback_detects_drift_independently_in_each_scope():
    native = _fixture()["native"]
    assert check_device("vyos", native, readback=native).comparison == "identical"
    changes = (
        ("eth0 isolated", "eth0 disable-learning"),
        ("source mac-address 02:00:00:00:10:10", "source mac-address 02:00:00:00:10:11"),
        ("mac-limit 65536", "mac-limit 65537"),
    )
    for old, new in changes:
        changed = native.replace(old, new)
        assert changed != native
        assert check_device("vyos", native, readback=changed).comparison == "different"


def test_supplement_types_exact_interface_and_dhcp_udp_criteria():
    native = _fixture()["native"]
    model = parse("vyos", native)[ROOT]["vyos-bridge-filter"]
    rules = model["filter-set"][0]["bridge-rule"]
    assert rules[0]["inbound-interface"] == "eth0"
    assert rules[1]["protocol"] == "udp"
    assert rules[1]["source-port"] == 68
    assert rules[1]["destination-port"] == 67
    assert rules[1]["inbound-interface"] == "eth0"
    assert rules[2]["protocol"] == "udp"
    assert rules[2]["source-port"] == 67
    assert rules[2]["destination-port"] == 68
    assert rules[2]["inbound-interface"] == "eth1"


def test_unmodeled_bridge_firewall_forms_still_reject():
    base = (
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action drop\n"
    )
    for criterion in (
        "inbound-interface group TRUSTED",
        "outbound-interface group LAN",
        "source group port-group DHCP",
        "source port bootps",
        "source port 67-68",
        "ethernet-type arp",
    ):
        with pytest.raises(ConfigError):
            parse("vyos", base + "set firewall bridge forward filter rule 10 " + criterion)


def test_invented_storm_port_security_snooping_dai_and_per_port_limit_paths_reject():
    unsupported = (
        "set interfaces ethernet eth0 storm-control broadcast 100",
        "set interfaces ethernet eth0 port-security maximum 2",
        "set interfaces bridge br10 member interface eth0 mac-limit 2",
        "set service dhcp-snooping enable",
        "set service dhcp-server snooping enable",
        "set interfaces bridge br10 member interface eth0 dhcp-snooping trust",
        "set interfaces bridge br10 member interface eth0 dynamic-arp-inspection",
        "set firewall bridge forward filter rule 10 dynamic-arp-inspection",
    )
    for line in unsupported:
        with pytest.raises(ConfigError):
            parse("vyos", line)


def test_static_projection_consumes_only_mac_filter_lines():
    native = _fixture()["native"]
    projection = Projection("vyos")
    statements = inspect("vyos", native).statements
    consumed = [statement for statement in statements if projection.consume(statement)]
    assert len(consumed) == 16
    assert all(statement.fields[1:3] == ("firewall", "bridge") for statement in consumed)
    assert projection.data()["filter-set"][0]["bridge-rule"][3]["action"] == "drop"


def test_fixture_claims_keep_native_features_distinct_from_codec_coverage():
    data = _fixture()
    evidence = {entry["control"]: entry for entry in data["evidence"]}
    assert set(evidence) == {
        "bridge-member-isolated",
        "bridge-member-disable-learning",
        "bridge-firewall-static-mac-interface-dhcp-filter",
        "vpp-mac-limit",
    }
    assert "DHCP" in evidence["bridge-firewall-static-mac-interface-dhcp-filter"]["limit"]
    assert data["documented_but_not_typed_by_this_projection"] == [
        "bridge firewall named custom rule sets and jump actions",
        "bridge firewall interface groups and port groups",
        "named service ports and port ranges",
        "non-transport protocol selectors and other packet criteria",
    ]
