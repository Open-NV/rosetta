"""Run the CONFIG_DB VRRP design examples without claiming daemon acceptance."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate

ROWS = {
    "VRRP": {
        "Vlan100|5": {
            "vrid": "5",
            "vip": "192.0.2.1/24,192.0.2.2/24",
            "adv_interval": "2",
            "priority": "98",
            "pre_empt": "False",
            "version": "2",
        }
    },
    "VRRP6": {
        "Vlan100|5": {
            "vrid": "5",
            "vip": "2001:db8::2/64,2001:db8::1/64",
            "pre_empt": "true",
            "priority": "105",
        }
    },
}


def test_dual_stack_preserves_input_without_declaring_parent_interfaces():
    model = parse("sonic", json.dumps(ROWS))
    v4, v6 = model[ROOT]["routing"]["sonic-vrrp"]
    assert v4["family"] == "ipv4" and v4["preempt"] is False
    assert v6["family"] == "ipv6" and v6["preempt"] is True
    assert json.loads(translate("sonic", model)) == ROWS
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_vrrp_capture_round_trip():
    path = (
        Path(__file__).parents[2]
        / "fixtures/captures/sonic/campaigns/sonic-services-5/sonic-vrrp-ipv4-configdb.json"
    )
    data = json.loads(path.read_text())["sanitized_readback_config"]
    assert json.loads(translate("sonic", parse("sonic", json.dumps(data)))) == data


def test_vrrp_merge_scopes_the_vrid_by_parent_and_address_family():
    edit = {"VRRP": {"Vlan100|5": {"vrid": "5", "vip": "192.0.2.4/24", "priority": "100"}}}
    candidate = merge(parse("sonic", json.dumps(edit)), parse("sonic", json.dumps(ROWS)))
    merged = json.loads(translate("sonic", candidate))
    assert merged["VRRP6"] == ROWS["VRRP6"]
    assert merged["VRRP"]["Vlan100|5"]["priority"] == "100"


@pytest.mark.parametrize(
    "attrs",
    [
        {"vrid": "3"},
        {"version": "1"},
        {"version": 3},
        {"adv_interval": "0"},
        {"adv_interval": "41", "version": "3"},
        {"adv_interval": "256", "version": "2"},
        {"priority": "255"},
        {"priority": "01"},
        {"priority": False},
        {"object": "track12"},
        {"pre_empt": True},
        {"pre_empt": "TRUE"},
        {"vip": "192.0.2.0/24"},
        {"vip": "192.0.2.255/24"},
        {"vip": "0.0.0.0"},
        {"vip": "192.0.2.1/24,192.0.2.1"},
        {"vip": "192.0.2.1,"},
        {"vip": "ff02::1"},
        {"vip": "224.0.0.18"},
        {"vip": "2001:db8::2/64"},
        {"vip": "not-an-address"},
    ],
)
def test_reject_invalid_native_rows(attrs):
    fields = {**ROWS["VRRP"]["Vlan100|5"], **attrs}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"VRRP": {"Vlan100|5": fields}}))


@pytest.mark.parametrize(
    "key",
    [
        "Vlan4095|5",
        "Loopback0|5",
        "Vlan100|0",
        "Ethernet4|256",
        "Vlan100|05",
        "PortChannel1",
        "Vlan100|1|5",
    ],
)
def test_reject_invalid_keys(key):
    with pytest.raises(ConfigError):
        parse(
            "sonic", json.dumps({"VRRP": {key: {"vrid": key.split("|")[-1], "vip": "192.0.2.1"}}})
        )


def test_vrrp6_has_implicit_version():
    fields = {**ROWS["VRRP6"]["Vlan100|5"], "version": "3"}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"VRRP6": {"Vlan100|5": fields}}))
