"""Check NAT flow selection against route-map and destination-pool policies."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_nat_flows

ROOT = Path(__file__).parents[2]
FIXTURES = {
    platform: {
        row["id"]: row["native"]
        for row in json.loads((ROOT / f"fixtures/research/{platform}.json").read_text())
        if row["id"]
        in {
            f"{platform}-nat44-dual-wan-route-map",
            f"{platform}-nat44-destination-pools",
        }
    }
    for platform in ("ios", "iosxe")
}
WAN1 = {"kind": "interface-overload", "interface": "GigabitEthernet0/1", "address": "198.51.100.2"}
WAN2 = {"kind": "interface-overload", "interface": "GigabitEthernet0/2", "address": "203.0.113.2"}
PARTNER = {
    "kind": "pool",
    "pool": "PARTNER-POOL",
    "first": "198.51.100.32",
    "last": "198.51.100.47",
}
INTERNET = {
    "kind": "pool-overload",
    "pool": "INTERNET-POOL",
    "first": "198.51.100.48",
    "last": "198.51.100.55",
}


def flow(outside, destination="198.18.0.10", source="192.0.2.10", expected=None):
    return {
        "direction": "outbound",
        "inside": "GigabitEthernet0/0",
        "outside": outside,
        "source": source,
        "destination": destination,
        "protocol": "udp",
        "source-port": 12345,
        "destination-port": 53,
        "expected": expected,
    }


def check(platform, fixture, cases):
    return check_nat_flows(platform, FIXTURES[platform][f"{platform}-{fixture}"], json.dumps(cases))


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_dual_wan_route_maps_select_the_matching_interface_and_address(platform):
    result = check(
        platform,
        "nat44-dual-wan-route-map",
        [flow("GigabitEthernet0/1", expected=WAN1), flow("GigabitEthernet0/2", expected=WAN2)],
    )
    assert result["passed_known_checks"]
    assert [row["matched"] for row in result["results"]] == [True, True]


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_wrong_exit_and_wrong_public_address_are_reported(platform):
    result = check(
        platform,
        "nat44-dual-wan-route-map",
        [
            flow("GigabitEthernet0/2", expected=WAN1),
            flow("GigabitEthernet0/1", expected={**WAN1, "address": WAN2["address"]}),
        ],
    )
    assert not result["passed_known_checks"]
    assert all(not row["matched"] and row["different"] for row in result["results"])


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_destination_pools_distinguish_partner_internet_and_acl_exclusion(platform):
    cases = [
        flow(
            "GigabitEthernet0/1",
            "203.0.113.8",
            expected=PARTNER,
        ),
        flow(
            "GigabitEthernet0/1",
            "198.18.0.10",
            expected=INTERNET,
        ),
        flow(
            "GigabitEthernet0/1", "203.0.113.8", source="192.0.3.10", expected={"kind": "no-match"}
        ),
    ]
    result = check(platform, "nat44-destination-pools", cases)
    assert result["passed_known_checks"]
    assert [row["matched"] for row in result["results"]] == [True, True, True]


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_simultaneously_selecting_dynamic_policies_are_rejected(platform):
    raw = FIXTURES[platform][f"{platform}-nat44-dual-wan-route-map"]
    raw = raw.replace("match interface GigabitEthernet0/2", "match interface GigabitEthernet0/1")
    raw = raw.replace(
        "route-map BACKUP interface GigabitEthernet0/2",
        "route-map BACKUP interface GigabitEthernet0/1",
    )
    with pytest.raises(ConfigError):
        check_nat_flows(platform, raw, json.dumps([flow("GigabitEthernet0/1", expected=WAN1)]))
