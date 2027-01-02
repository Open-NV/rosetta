"""Check output ACL decisions for dynamic NAT pool translations."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_nat_flows

ROOT = Path(__file__).parents[2]
NATIVE = {
    p: next(
        row["native"]
        for row in json.loads((ROOT / f"fixtures/research/{p}.json").read_text())
        if row["id"] == f"{p}-nat44-destination-pools"
    )
    for p in ("ios", "iosxe")
}


def flow(**changes):
    row = {
        "direction": "outbound",
        "inside": "GigabitEthernet0/0",
        "outside": "GigabitEthernet0/1",
        "source": "192.0.2.10",
        "destination": "203.0.113.8",
        "protocol": "tcp",
        "source-port": 50000,
        "destination-port": 443,
        "expected": {
            "kind": "pool",
            "pool": "PARTNER-POOL",
            "first": "198.51.100.32",
            "last": "198.51.100.47",
        },
        "egress-acl": {"name": "OUT", "action": "permit", "sequence": 10},
    }
    row.update(changes)
    return row


def check(platform, acl, row=None):
    raw = NATIVE[platform] + f"\ninterface GigabitEthernet0/1\n ip access-group OUT out\n!\n{acl}\n"
    return check_nat_flows(platform, raw, json.dumps([row or flow()]))["results"][0]


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_pool_acl_permits_all_or_none_of_the_possible_addresses(platform):
    all_pool = "ip access-list extended OUT\n 10 permit tcp 198.51.100.32 0.0.0.0 any eq 443"
    # A /27 wildcard covers every address in this pool.
    all_pool = all_pool.replace("198.51.100.32 0.0.0.0", "198.51.100.32 0.0.0.31")
    result = check(platform, all_pool)
    assert result["matched"] and result["egress-acl"]["sequence"] == 10
    none = "ip access-list extended OUT\n 10 permit tcp host 198.51.100.200 any eq 443"
    denied = check(platform, none, flow(**{"egress-acl": {"name": "OUT", "action": "deny"}}))
    assert denied["matched"] and denied["egress-acl"]["implicit"]


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_partial_noncontiguous_pool_match_is_refused(platform):
    acl = "ip access-list extended OUT\n 10 permit tcp 198.51.100.32 0.0.0.21 any eq 443"
    with pytest.raises(ConfigError):
        check(platform, acl)


def test_destination_mismatch_skips_rule_and_destination_port_filters_pat():
    acl = "ip access-list extended OUT\n 10 permit tcp any host 198.18.0.1 eq 443\n 20 permit tcp any any eq 443"
    result = check(
        "iosxe", acl, flow(**{"egress-acl": {"name": "OUT", "action": "permit", "sequence": 20}})
    )
    assert result["matched"] and result["egress-acl"]["sequence"] == 20
    # Use the existing overload pool and verify a destination-port match.
    pat_flow = flow(
        destination="198.18.0.10",
        expected={
            "kind": "pool-overload",
            "pool": "INTERNET-POOL",
            "first": "198.51.100.48",
            "last": "198.51.100.55",
        },
    )
    pat = (
        NATIVE["iosxe"]
        + "\ninterface GigabitEthernet0/1\n ip access-group OUT out\n!\nip access-list extended OUT\n 10 permit tcp any any eq 443\n"
    )
    assert check_nat_flows("iosxe", pat, json.dumps([pat_flow]))["results"][0]["matched"]


def test_pat_runtime_source_port_match_is_refused():
    raw = (
        NATIVE["iosxe"]
        + "\ninterface GigabitEthernet0/1\n ip access-group OUT out\n!\nip access-list extended OUT\n 10 permit tcp any eq 50000 any\n"
    )
    row = flow(
        destination="198.18.0.10",
        expected={
            "kind": "pool-overload",
            "pool": "INTERNET-POOL",
            "first": "198.51.100.48",
            "last": "198.51.100.55",
        },
    )
    with pytest.raises(ConfigError):
        check_nat_flows("iosxe", raw, json.dumps([row]))
