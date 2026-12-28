"""Scale and boundary tests for DHCP interval validation."""

from __future__ import annotations

import ipaddress

import pytest

from opennv_rosetta.cisco_dhcp import validate as validate_cisco
from opennv_rosetta.dhcp_intervals import contains, has_overlap, interval_index
from opennv_rosetta.dhcp_scopes import validate as validate_scopes
from opennv_rosetta.model import ConfigError


def _prefixes(count):
    base = int(ipaddress.IPv4Address("10.0.0.0"))
    for offset in range(count):
        network = ipaddress.IPv4Network((base + offset * 4, 30))
        yield network


def test_interval_overlap_and_point_queries_keep_inclusive_boundaries():
    assert not has_overlap([(1, 2), (3, 4), (9, 9)])
    assert has_overlap([(1, 4), (4, 8)])
    assert has_overlap([(1, 10), (2, 3), (20, 21)])
    index = interval_index([(10, 20), (30, 40)])
    assert not contains(index, 9)
    assert contains(index, 10)
    assert contains(index, 20)
    assert not contains(index, 21)
    assert contains(index, 40)


def test_thousand_disjoint_eos_scopes_are_valid_and_one_overlap_is_rejected():
    subnets = []
    for network in _prefixes(1000):
        first = str(network.network_address + 1)
        last = str(network.network_address + 2)
        subnets.append({"prefix": str(network), "range": [{"start": first, "stop": last}]})
    validate_scopes({"profile": "eos", "subnet": subnets})
    subnets.append(
        {
            "prefix": str(ipaddress.IPv4Network((int(ipaddress.IPv4Address("10.0.0.0")) + 4, 30))),
            "range": [{"start": "10.0.0.5", "stop": "10.0.0.6"}],
        }
    )
    with pytest.raises(ConfigError):
        validate_scopes({"profile": "eos", "subnet": subnets})


def test_thousand_cisco_pools_are_grouped_by_vrf_for_overlap_checks():
    pools = [
        {"name": f"POOL-{index}", "network": str(network)}
        for index, network in enumerate(_prefixes(1000))
    ]
    validate_cisco({"profile": "iosxe", "pool": pools})
    pools.append({"name": "OVERLAP", "network": "10.0.0.0/30"})
    with pytest.raises(ConfigError):
        validate_cisco({"profile": "iosxe", "pool": pools})


def test_same_cisco_prefix_is_valid_in_distinct_vrfs():
    validate_cisco(
        {
            "profile": "iosxe",
            "pool": [
                {"name": "BLUE", "vrf": "BLUE", "network": "192.0.2.0/24"},
                {"name": "RED", "vrf": "RED", "network": "192.0.2.0/24"},
            ],
        }
    )
