"""Common routed and access-port examples retain their key values."""

from pathlib import Path

import pytest

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2] / "fixtures/common"

CASES = [
    ("ios", "cfg", "GigabitEthernet0/0", "WAN-TO-ISP", "192.0.2.2/30", "192.0.2.1", None, None),
    ("iosxe", "cfg", "GigabitEthernet0/0/0", "WAN-TO-ISP", "192.0.2.2/30", "192.0.2.1", None, None),
    (
        "iosxe_sdwan",
        "cfg",
        "GigabitEthernet0/0/0",
        "WAN-TO-ISP",
        "192.0.2.2/30",
        "192.0.2.1",
        None,
        None,
    ),
    (
        "nxos",
        "cfg",
        "Ethernet1/1",
        "RFC5737-TRANSIT-UPLINK",
        "198.51.100.0/31",
        "198.51.100.1",
        ("Ethernet1/2", 120),
        (64512, "198.51.100.1", 64513),
    ),
    (
        "iosxr",
        "cfg",
        "GigabitEthernet0/0/0/0",
        "RFC5737-TRANSIT-UPLINK",
        "198.51.100.0/31",
        "198.51.100.1",
        None,
        (64512, "198.51.100.1", 64513),
    ),
    (
        "eos",
        "cfg",
        "Ethernet1",
        "RFC5737-TRANSIT-UPLINK",
        "198.51.100.0/31",
        "198.51.100.1",
        ("Ethernet2", 120),
        (64512, "198.51.100.1", 64513),
    ),
    ("sonic", "json", "Ethernet0", "UPLINK", "192.0.2.1/24", "192.0.2.2", ("Ethernet4", 120), None),
    ("vyos", "cfg", "eth0", "UPLINK", "192.0.2.1/24", "192.0.2.2", None, None),
]


@pytest.mark.parametrize(
    "profile,suffix,wan,description,address,next_hop,access,bgp",
    CASES,
    ids=[case[0] for case in CASES],
)
def test_common_network_roundtrip(
    profile, suffix, wan, description, address, next_hop, access, bgp
):
    raw = (BASE / f"{profile}.{suffix}").read_text()
    model = parse(profile, raw)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    assert not check_references(model)

    device = model[ROOT]
    interfaces = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
    config = interfaces[wan]
    assert config["description"] == description
    assert config["address"] == [address]
    assert config.get("enabled", True) is True
    assert device["routing"]["static-route"] == [{"prefix": "0.0.0.0/0", "next-hop": next_hop}]

    if access:
        access_name, vlan_id = access
        assert interfaces[access_name]["description"]
        assert interfaces[access_name].get("enabled", True) is True
        if profile == "sonic":
            assert device["vlans"]["member"] == [
                {"vlan-id": vlan_id, "interface": access_name, "tagging-mode": "untagged"}
            ]
        else:
            assert interfaces[access_name]["mode"] == "access"
            assert interfaces[access_name]["access-vlan"] == vlan_id

    if bgp:
        local_as, peer, remote_as = bgp
        route_bgp = device["routing"]["bgp"]
        assert route_bgp["config"]["local-as"] == local_as
        neighbor = next(row for row in route_bgp["neighbor"] if row["address"] == peer)
        assert neighbor["config"]["remote-as"] == remote_as
