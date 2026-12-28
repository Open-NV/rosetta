import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate

CAPTURES = Path(__file__).parents[2] / "fixtures/captures/sonic"


def model(table, rows):
    return parse("sonic", json.dumps({table: rows}))


@pytest.mark.parametrize(
    ("table", "rows"),
    [
        (
            "VLAN_MEMBER",
            {
                "Vlan1|Ethernet1": {"tagging_mode": "untagged"},
                "Vlan2|Ethernet1": {"tagging_mode": "untagged"},
            },
        ),
        ("VLAN_MEMBER", {"Vlan2|PortChannel0": {"tagging_mode": "trunk"}}),
        ("VLAN_MEMBER", {"Vlan2|Ethernet1": {"tagging_mode": "tagged", "extra": "x"}}),
        ("VLAN_MEMBER", {"Vlan2|Loopback0": {"tagging_mode": "tagged"}}),
        ("PORTCHANNEL_MEMBER", {"PortChannel1|Ethernet1": {}, "PortChannel2|Ethernet1": {}}),
        ("PORTCHANNEL_MEMBER", {"PortChannel99|PortChannel2": {}}),
        ("PORTCHANNEL", {"PortChannel1": {"min_links": "0"}}),
        ("PORTCHANNEL", {"PortChannel1": {"min_links": "1025"}}),
        ("PORTCHANNEL", {"Ethernet1": {"mtu": "1500"}}),
        ("PORT", {"Ethernet1": {"mtu": "9217"}}),
        ("PORT", {"Ethernet1": {"speed": "1000000", "lanes": "1,1"}}),
        ("PORT", {"Ethernet1": {"speed": "1600001"}}),
        ("PORT", {"Ethernet1": {"speed": 100000}}),
        ("PORT", {"Ethernet1": {"fec": "unverified"}}),
        ("VRF", {"VrfABC": {"vni": "16777216"}}),
        ("VLAN_INTERFACE", {"Vlan4095|192.0.2.2/24": {}}),
        ("VLAN_SUB_INTERFACE", {"Ethernet1.0|192.0.2.2/24": {}}),
        ("PORTCHANNEL_INTERFACE", {"Vlan2|192.0.2.2/24": {}}),
        (
            "STATIC_ROUTE",
            {"203.0.113.0/24": {"nexthop": "192.0.2.2", "ifname": "Ethernet0,Ethernet1"}},
        ),
    ],
)
def test_reject_inconsistent_sonic_rows(table, rows):
    with pytest.raises(ConfigError):
        model(table, rows)


def test_membership_merge_changes_one_key_and_rejects_two_untagged():
    base = model(
        "VLAN_MEMBER",
        {
            "Vlan11|Ethernet0": {"tagging_mode": "untagged"},
            "Vlan12|Ethernet0": {"tagging_mode": "tagged"},
        },
    )
    update = model("VLAN_MEMBER", {"Vlan12|Ethernet0": {"tagging_mode": "untagged"}})
    with pytest.raises(ConfigError):
        merge(update, base)
    first = merge(model("VLAN_MEMBER", {"Vlan11|Ethernet0": {"tagging_mode": "tagged"}}), base)
    assert [x["tagging-mode"] for x in merge(update, first)[ROOT]["vlans"]["member"]] == [
        "tagged",
        "untagged",
    ]


@pytest.mark.parametrize(
    "capture",
    sorted(
        p
        for p in CAPTURES.glob("sonic-*.json")
        if p.stem
        in {
            "sonic-port-basic",
            "sonic-vlan-members",
            "sonic-portchannel-lacp",
            "sonic-vlan-interface-ipv4",
            "sonic-routed-interface-ipv4",
            "sonic-loopback-addresses",
            "sonic-portchannel-address",
            "sonic-vrf",
            "sonic-vlan-subinterface",
            "sonic-static-route",
            "sonic-interface-ipv6",
            "sonic-vlan-ipv6",
            "sonic-portchannel-l3-v6",
            "sonic-loopback-v6",
            "sonic-ntp",
            "sonic-port-breakout-doc-shape",
        }
    ),
    ids=lambda p: p.stem,
)
def test_captured_readback_supported_subset(capture):
    row = json.loads(capture.read_text())
    native = row["sanitized_readback_config"]
    candidate = parse("sonic", json.dumps(native))
    rendered = json.loads(translate("sonic", candidate))
    # Newly materialized base interface rows are allowed. NTP can express the
    # server IP as the key alone. All other provided fields must survive.
    for table, entries in native.items():
        for key, fields in entries.items():
            supplied = fields.copy()
            if table == "NTP_SERVER" and supplied.get("server_address") == key:
                supplied.pop("server_address")
            assert rendered[table][key] == supplied


def test_sonic_aggregate_membership_does_not_invent_lacp_active():
    cfg = model("PORTCHANNEL_MEMBER", {"PortChannel123|Ethernet0": {}})
    for os in ("ios", "iosxe", "nxos", "eos"):
        with pytest.raises(ConfigError):
            translate(os, cfg)


def test_vlan_subinterface_long_name_admin_status_and_prefix_round_trip():
    native = {
        "VLAN_SUB_INTERFACE": {
            "Ethernet104.410": {"admin_status": "up"},
            "Ethernet104.410|198.51.100.10/31": {},
        }
    }
    candidate = parse("sonic", json.dumps(native))
    row = candidate[ROOT]["interfaces"]["interface"][0]
    assert row == {
        "name": "Ethernet104.410",
        "config": {
            "name": "Ethernet104.410",
            "enabled": True,
            "address": ["198.51.100.10/31"],
        },
    }
    assert json.loads(translate("sonic", candidate)) == native


def test_vlan_subinterface_long_name_accepts_admin_status_and_vrf_together():
    native = {
        "VRF": {"VrfLab": {}},
        "VLAN_SUB_INTERFACE": {
            "Ethernet104.410": {"admin_status": "down", "vrf_name": "VrfLab"},
        },
    }
    candidate = parse("sonic", json.dumps(native))
    row = candidate[ROOT]["interfaces"]["interface"][0]
    assert row["config"]["enabled"] is False
    assert row["config"]["vrf"] == "VrfLab"
    assert json.loads(translate("sonic", candidate)) == native


@pytest.mark.parametrize(
    ("table", "rows"),
    [
        ("VLAN_SUB_INTERFACE", {"Ethernet104.410": {"mtu": "1500"}}),
        (
            "VLAN_SUB_INTERFACE",
            {"Ethernet104.410|198.51.100.10/31": {"admin_status": "up"}},
        ),
        ("VLAN_INTERFACE", {"Vlan410": {"admin_status": "up"}}),
        ("VLAN_SUB_INTERFACE", {"Ethernet104.410": {"admin_status": "enabled"}}),
    ],
)
def test_vlan_subinterface_rejects_unsupported_fields_and_address_row_fields(table, rows):
    with pytest.raises(ConfigError):
        model(table, rows)


def test_sonic_vlan_subinterface_renderer_rejects_unmapped_interface_attributes():
    candidate = model("VLAN_SUB_INTERFACE", {"Ethernet104.410": {"admin_status": "up"}})
    candidate[ROOT]["interfaces"]["interface"][0]["config"]["mtu"] = 1500
    with pytest.raises(ConfigError, match="subinterface attribute"):
        translate("sonic", candidate)
