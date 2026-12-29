"""Offline checks for the reverse-order global-only cEOS RIPv2 trial."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign import run as campaign
from lab.eos.rip import invoke
from lab.eos.rip.peer_worker import FILTERED_EOS_PREFIXES, FILTERED_PREFIXES

ROOT = Path(__file__).parents[2]
MANIFEST = ROOT / "lab/eos/campaign/rip-partner-d-v1.json"


def test_d_campaign_has_only_reversed_global_filter_bindings():
    manifest = json.loads(MANIFEST.read_text())
    assert manifest["case_set_id"] == "eos-rip-partner-d-v1"
    _, cases, _ = campaign.get_case_set("eos-rip-partner-d-v1")
    assert [case["id"] for case in cases] == [
        "rip-peer-link",
        "rip-peer-local-1",
        "rip-peer-local-2",
        "eos-rip-g-in",
        "eos-rip-g-out",
        "rip-peer-process",
    ]
    config = "\n".join(line for case in cases for line in case["expected"])
    assert "ip prefix-list EOS-RIP-G-IN seq 10 permit 203.0.113.128/25" in config
    assert "ip prefix-list EOS-RIP-G-OUT seq 10 permit 198.51.100.2/32" in config
    assert "distribute-list in route-map EOS-RIP-G-IN" in config
    assert "distribute-list out route-map EOS-RIP-G-OUT" in config
    assert "EOS-RIP-I-" not in config
    assert "Ethernet1" not in "\n".join(
        line for line in config.splitlines() if "distribute-list" in line
    )
    assert FILTERED_PREFIXES[1] in config
    assert FILTERED_EOS_PREFIXES["b"] in config


def test_d_target_uses_existing_b_isolated_peer_expectations():
    local, remote = invoke.targets("d")
    assert (local, remote) == (FILTERED_EOS_PREFIXES["b"], FILTERED_PREFIXES[1])
    assert invoke.targets("a") == (FILTERED_EOS_PREFIXES["a"], FILTERED_PREFIXES[0])


def _route(interface, route_type, nexthop=None):
    via = {"interface": interface}
    if nexthop:
        via["nexthopAddr"] = nexthop
    return {"routeType": route_type, "vias": [via]}


def test_d_route_projection_accepts_only_reversed_partner_prefix():
    table = {
        "192.0.2.100/30": _route("Ethernet1", "connected"),
        "198.51.100.1/32": _route("Loopback101", "connected"),
        "198.51.100.2/32": _route("Loopback102", "connected"),
        "203.0.113.128/25": _route("Ethernet1", "RIP", "192.0.2.102"),
    }
    projected = invoke.project(table, "d")
    assert projected["203.0.113.128/25"] == {
        "interface": "Ethernet1",
        "routeType": "RIP",
        "nexthopAddr": "192.0.2.102",
    }
    assert "198.51.100.2/32" in projected
    with pytest.raises(invoke.peer.CheckError):
        invoke.project({**table, "203.0.113.0/25": _route("Ethernet1", "RIP", "192.0.2.102")}, "d")
