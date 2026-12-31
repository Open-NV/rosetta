import copy
import json

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig_sonic_vlan import collapse_members, expand_members

NATIVE = {
    "VLAN": {
        "Vlan110": {"vlanid": "110", "admin_status": "up"},
        "Vlan120": {"vlanid": "120", "admin_status": "up"},
        "Vlan123": {"vlanid": "123", "admin_status": "up"},
    },
    "VLAN_MEMBER": {
        "Vlan110|Ethernet0": {"tagging_mode": "untagged"},
        "Vlan120|Ethernet0": {"tagging_mode": "tagged"},
        "Vlan123|Ethernet0": {"tagging_mode": "tagged"},
        "Vlan120|PortChannel12": {"tagging_mode": "untagged"},
    },
    "PORT": {"Ethernet0": {"description": "uplink", "admin_status": "up"}},
}


def device():
    return copy.deepcopy(parse("sonic", json.dumps(NATIVE))[ROOT])


def test_expand_collapse_members_preserves_metadata_and_declared_vlans():
    native = device()
    original_vlans = copy.deepcopy(native["vlans"]["vlan"])
    expand_members(native)
    ports = {row["name"]: row["config"] for row in native["interfaces"]["interface"]}
    assert ports["Ethernet0"] == {
        "name": "Ethernet0",
        "description": "uplink",
        "enabled": True,
        "mode": "trunk",
        "routed": False,
        "trunk-allowed": "110,120,123",
        "native-vlan": 110,
    }
    assert ports["PortChannel12"] == {
        "name": "PortChannel12",
        "mode": "access",
        "routed": False,
        "access-vlan": 120,
    }
    assert "member" not in native["vlans"]
    assert native["vlans"]["vlan"] == original_vlans

    collapse_members(native)
    assert native["vlans"]["member"] == [
        {"vlan-id": 110, "interface": "Ethernet0", "tagging-mode": "untagged"},
        {"vlan-id": 120, "interface": "Ethernet0", "tagging-mode": "tagged"},
        {"vlan-id": 123, "interface": "Ethernet0", "tagging-mode": "tagged"},
        {"vlan-id": 120, "interface": "PortChannel12", "tagging-mode": "untagged"},
    ]
    assert native["interfaces"]["interface"] == [
        {
            "name": "Ethernet0",
            "config": {"name": "Ethernet0", "description": "uplink", "enabled": True},
        }
    ]


def test_parse_and_translate_after_collapse():
    native = device()
    expand_members(native)
    collapse_members(native)
    restored = parse("sonic", translate("sonic", {ROOT: native}))[ROOT]
    assert restored["vlans"]["member"] == native["vlans"]["member"]
    assert restored["interfaces"]["interface"][0]["config"]["description"] == "uplink"


def test_membership_only_source_round_trips_without_port_rows():
    candidate = parse(
        "sonic",
        json.dumps(
            {
                "VLAN": {"Vlan120": {"vlanid": "120"}},
                "VLAN_MEMBER": {"Vlan120|Ethernet0": {"tagging_mode": "untagged"}},
            }
        ),
    )
    native = copy.deepcopy(candidate[ROOT])
    expand_members(native)
    assert native["interfaces"]["interface"] == [
        {
            "name": "Ethernet0",
            "config": {
                "name": "Ethernet0",
                "mode": "access",
                "routed": False,
                "access-vlan": 120,
            },
        }
    ]
    collapse_members(native)
    assert native["vlans"]["member"] == [
        {"vlan-id": 120, "interface": "Ethernet0", "tagging-mode": "untagged"}
    ]
    assert "interfaces" not in native
    assert (
        parse("sonic", translate("sonic", {ROOT: native}))[ROOT]["vlans"]["member"]
        == native["vlans"]["member"]
    )


@pytest.mark.parametrize(
    "members",
    [
        [{"vlan-id": 999, "interface": "Ethernet0", "tagging-mode": "tagged"}],
        [{"vlan-id": 110, "interface": "Ethernet0", "tagging-mode": "tagged"}] * 2,
        [
            {"vlan-id": 110, "interface": "Ethernet0", "tagging-mode": "untagged"},
            {"vlan-id": 120, "interface": "Ethernet0", "tagging-mode": "untagged"},
        ],
        [{"vlan-id": 110, "interface": "Ethernet1/1", "tagging-mode": "tagged"}],
    ],
)
def test_expand_rejects_unsafe_or_unsupported_memberships(members):
    candidate = device()
    candidate["vlans"]["member"] = members
    with pytest.raises(ConfigError):
        expand_members(candidate)


@pytest.mark.parametrize(
    "config",
    [
        {"mode": "access", "routed": False},
        {"mode": "access", "routed": False, "access-vlan": 110, "native-vlan": 110},
        {"mode": "trunk", "routed": False, "native-vlan": 110},
        {"mode": "trunk", "routed": False, "trunk-allowed": "none"},
        {"mode": "trunk", "routed": False, "trunk-allowed": "all"},
        {"mode": "trunk", "routed": False, "trunk-allowed": "120", "native-vlan": 110},
        {"mode": "trunk", "routed": False, "trunk-allowed": "110", "native-vlan": 110},
        {"mode": "trunk", "routed": False, "trunk-allowed": "4094"},
    ],
)
def test_collapse_rejects_lossy_or_undeclared_switching(config):
    candidate = {
        "vlans": {"vlan": [{"vlan-id": 110}, {"vlan-id": 120}], "member": []},
        "interfaces": {"interface": [{"name": "Ethernet0", "config": config}]},
    }
    with pytest.raises(ConfigError):
        collapse_members(candidate)


def test_collapse_keeps_unrelated_l3_interface_and_unrelated_member():
    candidate = device()
    l3 = {"name": "Ethernet4.120", "config": {"address": ["192.0.2.1/24"]}}
    candidate["interfaces"]["interface"].append(l3)
    expand_members(candidate)
    candidate["vlans"].setdefault("member", []).append(
        {"vlan-id": 120, "interface": "Ethernet4", "tagging-mode": "tagged"}
    )
    collapse_members(candidate)
    assert l3 in candidate["interfaces"]["interface"]
    assert any(member["interface"] == "Ethernet4" for member in candidate["vlans"]["member"])
