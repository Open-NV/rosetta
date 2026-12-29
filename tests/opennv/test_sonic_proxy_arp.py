"""Pinned SONiC ARP field projections preserve table scope and omission."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from tools.evidence import typed_feature
from tools.typed_cases import vectors

ROOT = Path(__file__).parents[2]


def native(text):
    return json.loads(translate("sonic", parse("sonic", text)))


def test_physical_proxy_arp_round_trips_with_mpls_and_vrf():
    config = {
        "INTERFACE": {
            "Ethernet0": {
                "mpls": "enable",
                "proxy_arp": "enabled",
                "vrf_name": "VrfBlue",
            }
        }
    }
    model = parse("sonic", json.dumps(config))
    projected = json.loads(translate("sonic", model))
    assert projected["INTERFACE"]["Ethernet0"] == config["INTERFACE"]["Ethernet0"]
    assert parse("sonic", json.dumps(projected)) == model


def test_physical_proxy_arp_round_trips_without_other_attributes():
    config = {"INTERFACE": {"Ethernet0": {"proxy_arp": "disabled"}}}
    projected = native(json.dumps(config))
    assert projected["INTERFACE"]["Ethernet0"] == config["INTERFACE"]["Ethernet0"]


def test_vlan_proxy_and_grat_arp_round_trip_with_ra_and_vrf():
    config = {
        "VLAN": {"Vlan214": {"vlanid": "214"}},
        "VLAN_INTERFACE": {
            "Vlan214": {
                "vrf_name": "VrfBlue",
                "proxy_arp": "disabled",
                "grat_arp": "enabled",
                "nd_ra_interval": "60",
                "nd_other_config_flag": "true",
            }
        },
    }
    model = parse("sonic", json.dumps(config))
    projected = json.loads(translate("sonic", model))
    assert projected["VLAN_INTERFACE"]["Vlan214"] == config["VLAN_INTERFACE"]["Vlan214"]
    assert parse("sonic", json.dumps(projected)) == model


@pytest.mark.parametrize(
    "fields",
    [
        {"proxy_arp": "enabled"},
        {"grat_arp": "disabled"},
        {"proxy_arp": "enabled", "grat_arp": "disabled"},
        {"proxy_arp": "disabled", "grat_arp": "enabled", "vrf_name": "VrfBlue"},
        {
            "proxy_arp": "enabled",
            "grat_arp": "disabled",
            "nd_ra_interval": "60",
            "nd_other_config_flag": "true",
        },
    ],
)
def test_vlan_arp_combinations_preserve_exact_config_db_fields(fields):
    config = {"VLAN_INTERFACE": {"Vlan214": fields}}
    projected = native(json.dumps(config))
    assert projected["VLAN_INTERFACE"]["Vlan214"] == fields


@pytest.mark.parametrize(
    "table,key,field,value",
    [
        ("INTERFACE", "Ethernet0", "proxy_arp", "true"),
        ("INTERFACE", "Ethernet0", "proxy_arp", True),
        ("INTERFACE", "Ethernet0", "proxy_arp", "enable"),
        ("VLAN_INTERFACE", "Vlan214", "proxy_arp", "false"),
        ("VLAN_INTERFACE", "Vlan214", "grat_arp", "disable"),
        ("VLAN_INTERFACE", "Vlan214", "grat_arp", False),
        ("VLAN_SUB_INTERFACE", "Ethernet0.214", "proxy_arp", "enabled"),
        ("PORTCHANNEL_INTERFACE", "PortChannel10", "proxy_arp", "enabled"),
    ],
)
def test_invalid_or_unsupported_arp_projection_is_rejected(table, key, field, value):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({table: {key: {field: value}}}))


def test_omission_is_not_materialized_as_disabled():
    config = {"INTERFACE": {"Ethernet0": {"mpls": "disable"}}}
    projected = native(json.dumps(config))
    assert projected["INTERFACE"]["Ethernet0"] == {"mpls": "disable"}
    assert "proxy_arp" not in projected["INTERFACE"]["Ethernet0"]
    assert "grat_arp" not in projected["INTERFACE"]["Ethernet0"]


def test_vlan_arp_omission_is_not_materialized_as_disabled():
    config = {
        "VLAN": {"Vlan214": {"vlanid": "214"}},
        "VLAN_INTERFACE": {"Vlan214": {"nd_ra_interval": "60"}},
    }
    projected = native(json.dumps(config))
    assert projected["VLAN_INTERFACE"]["Vlan214"] == {"nd_ra_interval": "60"}


def test_arp_controls_do_not_translate_to_other_platforms():
    model = parse("sonic", '{"INTERFACE":{"Ethernet0":{"proxy_arp":"enabled"}}}')
    with pytest.raises(ConfigError, match="SONiC ARP controls"):
        translate("ios", model)


def test_research_arp_cases_have_deterministic_typed_expectations():
    research = json.loads((ROOT / "fixtures/research/sonic.json").read_text())
    source = {row["id"]: row for row in research if row["id"].startswith("sonic-arp-")}
    typed = {
        row["id"][len("arpcontrol-") :]: row
        for row in vectors("sonic")
        if row["id"].startswith("arpcontrol-sonic-arp-")
    }
    assert len(source) == 12
    assert set(typed) == set(source)
    for case_id, row in typed.items():
        expected = parse("sonic", source[case_id]["native"])
        assert json.loads(row["native"]) == json.loads(source[case_id]["native"])
        assert row["expected"] == expected
        assert parse("sonic", row["native"]) == row["expected"]
        assert json.loads(translate("sonic", row["expected"])) == json.loads(row["native"])
        assert typed_feature(row) == "Neighbor discovery"
        configs = [
            interface["config"]
            for interface in row["expected"]["opennv-rosetta:device"]
            .get("interfaces", {})
            .get("interface", [])
        ]
        assert all("sonic-ra" not in config for config in configs)


def test_device_check_flags_arp_behavior_review():
    result = check_device("sonic", '{"VLAN_INTERFACE":{"Vlan214":{"proxy_arp":"enabled"}}}')
    assert result.candidate.round_trip
    assert "sonic-arp-control-behavior-review-required" in result.candidate.issues
