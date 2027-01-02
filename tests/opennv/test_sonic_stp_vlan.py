import json

import pytest

from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate
from opennv_rosetta.sonic_switching import config_db

NATIVE = {
    "STP": {"GLOBAL": {"mode": "pvst"}},
    "STP_VLAN": {
        "Vlan10": {
            "vlanid": "10",
            "enabled": "true",
            "forward_delay": "20",
            "hello_time": "3",
            "priority": "4096",
        },
        "Vlan20": {"enabled": "false"},
    },
    "STP_VLAN_PORT": {
        "Vlan10|Ethernet0": {"path_cost": "2000", "priority": "64"},
        "Vlan20|PortChannel12": {},
    },
}


def test_vlan_and_vlan_port_stp_round_trip_and_preserve_partial_rows():
    candidate = parse("sonic", json.dumps(NATIVE))
    switching = candidate[ROOT]["sonic-switching"]
    assert switching["vlan-stp"] == [
        {
            "vlan-id": 10,
            "configured-vlan-id": 10,
            "enabled": True,
            "forward-delay": 20,
            "hello-time": 3,
            "priority": 4096,
        },
        {"vlan-id": 20, "enabled": False},
    ]
    assert switching["vlan-port-stp"] == [
        {"vlan-id": 10, "interface": "Ethernet0", "path-cost": 2000, "priority": 64},
        {"vlan-id": 20, "interface": "PortChannel12"},
    ]
    rendered = json.loads(translate("sonic", candidate))
    assert rendered["STP_VLAN"] == {
        "Vlan10": {
            "vlanid": "10",
            "enabled": "true",
            "forward_delay": "20",
            "hello_time": "3",
            "priority": "4096",
        },
        "Vlan20": {"enabled": "false"},
    }
    assert rendered["STP_VLAN_PORT"] == {
        "Vlan10|Ethernet0": {"path_cost": "2000", "priority": "64"},
        "Vlan20|PortChannel12": {},
    }


@pytest.mark.parametrize(
    "table,key,row",
    [
        ("STP_VLAN", "Vlan0", {"enabled": "true"}),
        ("STP_VLAN", "Vlan01", {"enabled": "true"}),
        ("STP_VLAN", "Vlan4095", {"enabled": "true"}),
        ("STP_VLAN", "Vlan10", {"enabled": "true", "vlanid": "11"}),
        ("STP_VLAN", "Vlan10", {"forward_delay": "20"}),
        ("STP_VLAN", "Vlan10", {"enabled": "yes"}),
        ("STP_VLAN", "Vlan10", {"enabled": "true", "hello_time": "0"}),
        ("STP_VLAN", "Vlan10", {"enabled": "true", "max_age": "41"}),
        ("STP_VLAN", "Vlan10", {"enabled": "true", "priority": "61441"}),
        ("STP_VLAN", "Vlan10", {"enabled": "true", "unexpected": "x"}),
        ("STP_VLAN_PORT", "Vlan0|Ethernet0", {"priority": "32"}),
        ("STP_VLAN_PORT", "Vlan4095|Ethernet0", {"priority": "32"}),
        ("STP_VLAN_PORT", "Vlan10|Ethernet0|Ethernet4", {"priority": "32"}),
        ("STP_VLAN_PORT", "Vlan10|Ethernet0.10", {"priority": "32"}),
        ("STP_VLAN_PORT", "Vlan10|PortChannel1", {"path_cost": "0"}),
        ("STP_VLAN_PORT", "Vlan10|Ethernet0", {"priority": "241"}),
        ("STP_VLAN_PORT", "Vlan10|Ethernet0", {"unexpected": "x"}),
    ],
)
def test_invalid_vlan_stp_native_rows_rejected(table, key, row):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({table: {key: row}}))


@pytest.mark.parametrize(
    "native",
    [
        {"STP_VLAN": {"Vlan10": {"enabled": "true"}}, "STP": {"GLOBAL": {"mode": "mst"}}},
        {
            "STP_VLAN": {"Vlan10": {"enabled": "true"}},
            "STP_VLAN_PORT": {"Vlan10|Ethernet0": {"path_cost": "1"}},
            "STP": {"GLOBAL": {"mode": "mst"}},
        },
    ],
)
def test_vlan_scoped_settings_are_valid_in_both_stp_modes(native):
    assert parse("sonic", json.dumps(native))[ROOT]["sonic-switching"]["global"]["mode"] == "mst"


def test_typed_vlan_stp_duplicate_rows_and_profile_are_rejected():
    candidate = parse("sonic", json.dumps({"STP_VLAN": {"Vlan10": {"enabled": "true"}}}))
    switching = candidate[ROOT]["sonic-switching"]
    switching["vlan-stp"].append(dict(switching["vlan-stp"][0]))
    with pytest.raises(ConfigError, match="Duplicate"):
        config_db(switching)

    switching["vlan-stp"].pop()
    switching["profile"] = "eos"
    with pytest.raises(ConfigError):
        config_db(switching)


@pytest.mark.parametrize(
    "row",
    [
        {"vlan-id": 10, "enabled": "true"},
        {"vlan-id": 10, "configured-vlan-id": 11, "enabled": True},
        {"vlan-id": 10, "enabled": True, "priority": 61441},
        {"vlan-id": 10, "enabled": True, "surprise": 1},
    ],
)
def test_invalid_typed_vlan_stp_rejected(row):
    with pytest.raises(ConfigError):
        config_db({"profile": "sonic", "vlan-stp": [row]})


@pytest.mark.parametrize(
    "row",
    [
        {"vlan-id": 10, "interface": "Ethernet0", "priority": 241},
        {"vlan-id": 10, "interface": "Ethernet0.10", "path-cost": 200},
        {"vlan-id": 10, "interface": "PortChannel3", "path-cost": 200000001},
        {"vlan-id": 4095, "interface": "Ethernet0", "path-cost": 200},
    ],
)
def test_invalid_typed_vlan_port_stp_rejected(row):
    with pytest.raises(ConfigError):
        config_db({"profile": "sonic", "vlan-port-stp": [row]})
