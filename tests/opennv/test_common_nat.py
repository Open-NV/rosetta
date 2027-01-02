"""Shared NAT44 workflow semantics using inventory-mapped native examples.

The NAT fragments come from the ``typed_research`` case IDs in
``inventory/matrix.csv`` and ``inventory/research-map.psv``.  Their source
metadata in ``fixtures/research/{ios,iosxe,vyos}.json`` points to Cisco IOS /
IOS XE configuration guides and the VyOS NAT44 guide.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
FRAGMENTS = {
    "ios": ("ios-nat44-pool-pat", "ios-nat44-static-two-ports"),
    "iosxe": ("iosxe-nat44-pool-pat", "iosxe-nat44-static-two-ports"),
    "vyos": ("vyos-nat44-snat-pinned-host", "vyos-nat44-dnat-tcp"),
}


def case_text(profile: str, case_id: str) -> str:
    matrix = list(csv.DictReader((BASE / "inventory/matrix.csv").open()))
    row = next(row for row in matrix if row["platform"] == profile and row["feature"] == "NAT44")
    assert case_id in row["typed_research"].split()
    cases = json.loads((BASE / f"fixtures/research/{profile}.json").read_text())
    case = next(case for case in cases if case["id"] == case_id)
    assert case["source"].startswith(("https://www.cisco.com/", "https://docs.vyos.io/"))
    return case["native"]


def workflow(profile: str) -> str:
    if profile in {"ios", "iosxe"}:
        base = f"""hostname EDGE-{profile.upper()}
interface GigabitEthernet0/0
 description LAB LAN
 ip address 192.0.2.1 255.255.255.0
 ip nat inside
!
interface GigabitEthernet0/1
 description LAB WAN
 ip address 198.51.100.1 255.255.255.0
 ip nat outside
!
ip route 0.0.0.0 0.0.0.0 198.51.100.2
"""
    else:
        base = """set system host-name 'EDGE-VYOS'
set interfaces ethernet eth0 description 'LAB LAN'
set interfaces ethernet eth0 address '192.0.2.1/24'
set interfaces ethernet eth1 description 'LAB WAN'
set interfaces ethernet eth1 address '198.51.100.1/24'
set protocols static route '0.0.0.0/0' next-hop '198.51.100.2'
"""
    return base + "".join(case_text(profile, case_id) for case_id in FRAGMENTS[profile])


def test_common_nat44_workflows_keep_independent_semantics():
    for profile in FRAGMENTS:
        native = workflow(profile)
        model = parse(profile, native)
        rendered = translate(profile, model)
        assert parse(profile, rendered) == model
        assert check_device(profile, native, readback=rendered).passed_offline_checks
        assert not check_references(model)

        device = model[ROOT]
        interfaces = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
        (route,) = device["routing"]["static-route"]
        assert route == {"prefix": "0.0.0.0/0", "next-hop": "198.51.100.2"}
        nat = device["nat44"]

        if profile in {"ios", "iosxe"}:
            assert interfaces["GigabitEthernet0/0"]["address"] == ["192.0.2.1/24"]
            assert interfaces["GigabitEthernet0/1"]["address"] == ["198.51.100.1/24"]
            assert interfaces["GigabitEthernet0/0"]["nat44-role"]["side"] == "inside"
            assert interfaces["GigabitEthernet0/1"]["nat44-role"]["side"] == "outside"
            (pool,) = nat["address-pool"]
            (dynamic,) = nat["dynamic-mapping"]
            assert pool == {
                "name": "LAB-EDGE",
                "first": "198.51.100.17",
                "last": "198.51.100.29",
                "netmask": "255.255.255.240",
            }
            assert dynamic == {
                "access-list": "15",
                "pool": "LAB-EDGE",
                "overload": True,
                "position": 1,
            }
            (acl,) = device["access-lists"]["cli-acl"]
            (rule,) = acl["access-entry"]
            assert (acl["name"], rule["action"], rule["source"]) == (
                "15",
                "permit",
                {"address": "192.0.2.0", "wildcard": "0.0.0.255"},
            )
            tcp, udp = nat["static-mapping"]
            assert (
                tcp["protocol"],
                tcp["local-address"],
                tcp["local-port"],
                tcp["global-address"],
                tcp["global-port"],
            ) == ("tcp", "192.0.2.15", 443, "198.51.100.15", 8443)
            assert (
                udp["protocol"],
                udp["local-address"],
                udp["local-port"],
                udp["global-address"],
                udp["global-port"],
            ) == ("udp", "192.0.2.16", 5300, "198.51.100.15", 5300)
        else:
            source, destination = nat["translation-rule"]
            assert interfaces["eth0"]["address"] == ["192.0.2.1/24"]
            assert interfaces["eth1"]["address"] == ["198.51.100.1/24"]
            assert source == {
                "direction": "source",
                "number": 31,
                "outbound-interface": "eth1",
                "source-address": "192.0.2.31",
                "translation-address": "198.51.100.31",
            }
            assert destination == {
                "direction": "destination",
                "number": 120,
                "description": "Synthetic HTTPS endpoint",
                "inbound-interface": "eth1",
                "destination-address": "198.51.100.41",
                "protocol": "tcp",
                "destination-port": 8443,
                "translation-address": "192.0.2.41",
                "translation-port": 443,
            }


def test_losing_pat_overload_fails_the_readback_comparison():
    native = workflow("iosxe")
    lost_overload = native.replace("pool LAB-EDGE overload", "pool LAB-EDGE")
    assert lost_overload != native
    assert not check_device("iosxe", native, readback=lost_overload).passed_offline_checks
