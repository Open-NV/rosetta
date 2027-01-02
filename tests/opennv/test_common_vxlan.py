"""Common VXLAN and BGP EVPN values must survive native translation."""

import json
from pathlib import Path

from opennv_rosetta import ROOT, parse, translate

BASE = Path(__file__).parents[2]


def research(profile, case_id):
    rows = json.loads((BASE / f"fixtures/research/{profile}.json").read_text())
    return next(row["native"] for row in rows if row["id"] == case_id)


def replay(profile, case_id):
    native = research(profile, case_id)
    model = parse(profile, native)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    return model


def test_nxos_vxlan_and_bgp_evpn_retain_nve_and_vni():
    nve = replay("nxos", "nxos-vxlan-nve")[ROOT]["cisco-nve"]
    assert nve["feature"] == ["nv-overlay", "vn-segment-vlan-based"]
    assert nve["nve-interface"] == [
        {
            "name": "nve1",
            "member-vni": [{"vni": 50120, "replication": "ingress-bgp"}],
            "source-interface": "Loopback1",
            "host-reachability": "bgp",
        }
    ]

    bgp = replay("nxos", "nxos-evpn-bgp-af")[ROOT]["routing"]["bgp"]
    assert bgp["config"]["local-as"] == 64512
    assert bgp["evpn"] == {"profile": "nxos", "global-family": True}


def test_eos_vxlan_and_bgp_evpn_retain_vtep_vlan_and_route_target():
    device = replay("eos", "eos-vxlan-vtep")[ROOT]
    vxlan = device["eos-vxlan"]["vxlan-interface"][0]
    assert vxlan == {
        "name": "Vxlan1",
        "source-interface": "Loopback0",
        "vlan-map": [{"vlan": 120, "vni": 10120}],
    }
    loopback = next(row for row in device["interfaces"]["interface"] if row["name"] == "Loopback0")
    assert loopback["config"]["address"] == ["192.0.2.20/32"]

    device = replay("eos", "eos-bgp-evpn")[ROOT]
    bgp = device["routing"]["bgp"]
    assert bgp["config"]["local-as"] == 64512
    assert bgp["neighbor"] == [{"address": "192.0.2.21", "config": {"remote-as": 64513}}]
    assert bgp["evpn"] == {
        "profile": "eos",
        "global-family": True,
        "evpn-peer": [{"address": "192.0.2.21", "activate": True}],
    }
    assert device["eos-vxlan"]["bgp-vlan"] == [
        {
            "vlan": 120,
            "rd": "192.0.2.20:120",
            "route-target": "64512:10120",
            "redistribute-learned": True,
        }
    ]
