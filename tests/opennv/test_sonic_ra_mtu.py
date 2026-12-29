import json

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


@pytest.mark.parametrize(
    "table,key",
    [
        ("INTERFACE", "Ethernet0"),
        ("VLAN_INTERFACE", "Vlan214"),
        ("PORTCHANNEL_INTERFACE", "PortChannel10"),
        ("VLAN_SUB_INTERFACE", "Ethernet0.214"),
    ],
)
@pytest.mark.parametrize("value", ["1", "1500", "65535"])
def test_nd_mtu_round_trips_on_each_upstream_ra_interface_table(table, key, value):
    config = {table: {key: {"nd_mtu": value}}}
    candidate = parse("sonic", json.dumps(config))
    row = next(r for r in candidate[ROOT]["interfaces"]["interface"] if r["name"] == key)
    assert row["config"]["sonic-ra"] == {"profile": "sonic", "nd-mtu": int(value)}
    assert json.loads(translate("sonic", candidate)) == config


@pytest.mark.parametrize(
    "table,key,fields",
    [
        ("INTERFACE", "Ethernet0", {"nd_mtu": "1500", "mpls": "enable"}),
        (
            "VLAN_INTERFACE",
            "Vlan214",
            {
                "nd_mtu": "1500",
                "proxy_arp": "enabled",
                "grat_arp": "disabled",
                "vrf_name": "VrfBLUE",
            },
        ),
        ("PORTCHANNEL_INTERFACE", "PortChannel10", {"nd_mtu": "1500", "vrf_name": "VrfBLUE"}),
        ("VLAN_SUB_INTERFACE", "Ethernet0.214", {"nd_mtu": "1500", "vrf_name": "VrfBLUE"}),
    ],
)
def test_nd_mtu_preserves_other_supported_interface_attributes(table, key, fields):
    config = {table: {key: fields}}
    assert json.loads(translate("sonic", parse("sonic", json.dumps(config)))) == config


@pytest.mark.parametrize("value", ["0", "65536", "01", "-1", "1.0", 1500, True, None])
def test_nd_mtu_rejects_invalid_config_db_values(value):
    config = {"INTERFACE": {"Ethernet0": {"nd_mtu": value}}}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(config))


@pytest.mark.parametrize("name", ["Loopback0"])
def test_nd_mtu_rejects_interface_table_without_upstream_ra_grouping(name):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"LOOPBACK_INTERFACE": {name: {"nd_mtu": "1500"}}}))


def test_nd_mtu_is_not_a_local_interface_mtu_or_pmtud_setting():
    config = {
        "PORT": {"Ethernet0": {"mtu": "1500"}},
        "INTERFACE": {"Ethernet0": {"nd_mtu": "1400"}},
    }
    candidate = parse("sonic", json.dumps(config))
    row = next(r for r in candidate[ROOT]["interfaces"]["interface"] if r["name"] == "Ethernet0")
    assert row["config"]["sonic-ra"]["nd-mtu"] == 1400
    assert row["config"]["mtu"] == 1500
    assert json.loads(translate("sonic", candidate)) == config


def test_nd_mtu_does_not_silently_render_to_another_platform():
    candidate = parse("sonic", json.dumps({"INTERFACE": {"Ethernet0": {"nd_mtu": "1500"}}}))
    with pytest.raises(ConfigError, match="SONiC router-advertisement"):
        translate("eos", candidate)


def test_nd_mtu_has_explicit_advertisement_behavior_review_issue():
    checked = check_device("sonic", json.dumps({"INTERFACE": {"Ethernet0": {"nd_mtu": "1500"}}}))
    assert (
        "sonic-ra-mtu-advertisement-and-host-behavior-review-required" in checked.candidate.issues
    )


def test_omitted_nd_mtu_is_not_injected_into_other_ra_configuration():
    config = {"VLAN_INTERFACE": {"Vlan214": {"nd_ra_interval": "60"}}}
    candidate = parse("sonic", json.dumps(config))
    row = next(r for r in candidate[ROOT]["interfaces"]["interface"] if r["name"] == "Vlan214")
    assert row["config"]["sonic-ra"] == {"profile": "sonic", "interval-s": 60}
    assert json.loads(translate("sonic", candidate)) == config


@pytest.mark.parametrize("value", [0, 65536, True, "1500"])
def test_edited_candidate_rejects_invalid_nd_mtu_types_and_bounds(value):
    candidate = parse("sonic", json.dumps({"INTERFACE": {"Ethernet0": {"nd_mtu": "1500"}}}))
    row = next(r for r in candidate[ROOT]["interfaces"]["interface"] if r["name"] == "Ethernet0")
    row["config"]["sonic-ra"]["nd-mtu"] = value
    with pytest.raises(ConfigError):
        translate("sonic", candidate)
