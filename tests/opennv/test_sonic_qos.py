"""Traffic-class map semantics and lower-level CONFIG_DB evidence."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate, validate

CAPTURES = Path(__file__).resolve().parents[2] / "fixtures/captures/sonic"
ACCESS = CAPTURES / "campaigns/sonic-access-36"
MAPS = {
    "DSCP_TO_TC_MAP": ("dscp-to-tc", 63, 15),
    "DOT1P_TO_TC_MAP": ("dot1p-to-tc", 7, 15),
    "TC_TO_QUEUE_MAP": ("tc-to-queue", 15, 9),
    "TC_TO_DSCP_MAP": ("tc-to-dscp", 15, 63),
}


def project(data):
    return parse("sonic", json.dumps(data))


@pytest.mark.parametrize("table", MAPS)
def test_all_pinned_numeric_domains_and_shared_map_references(table):
    kind, source_limit, target_limit = MAPS[table]
    entries = {str(i): str(i % (target_limit + 1)) for i in range(source_limit + 1)}
    entries[str(source_limit)] = str(target_limit)
    data = {
        "PORT_QOS_MAP": {key: {table.lower(): "LAB"} for key in ("global", "Ethernet4")},
        table: {"LAB": entries},
    }
    model = project(data)
    projection = model[ROOT]["sonic-qos"]
    assert projection["qos-map"] == [
        {
            "kind": kind,
            "name": "LAB",
            "map-entry": [{"input": int(k), "output": int(v)} for k, v in entries.items()],
        }
    ]
    assert projection["qos-binding"] == [
        {"port": "global", kind: "LAB"},
        {"port": "Ethernet4", kind: "LAB"},
    ]
    assert json.loads(translate("sonic", model)) == data
    for source, target in [(source_limit + 1, 0), (0, target_limit + 1)]:
        with pytest.raises(ConfigError):
            project({table: {"LAB": {str(source): str(target)}}})
        projection["qos-map"][0]["map-entry"] = [{"input": source, "output": target}]
        with pytest.raises(ConfigError):
            validate(model)


@pytest.mark.parametrize(
    "key",
    [
        "dscp-to-tc",
        "dscp-default-classes",
        "dot1p-to-tc",
        "tc-to-queue",
        "tc-to-dscp",
        "port-marking-map",
        "port-classifier-map",
        "dot1p-port-map",
    ],
)
def test_captured_mappings_match_their_typed_round_trip(key):
    report = json.loads((ACCESS / f"sonic-more-qos-{key}.json").read_text())
    assert report["status"] == "passed"
    model = project(report["sanitized_readback_config"])
    assert json.loads(translate("sonic", model)) == report["expected_config"]


def test_a_database_match_is_insufficient_for_a_portchannel_target():
    report = json.loads((ACCESS / "sonic-more-qos-portchannel-map.json").read_text())
    assert report["status"] == "passed"
    with pytest.raises(ConfigError):
        project(report["sanitized_readback_config"])


@pytest.mark.parametrize("key", ["pfc_enable", "pfcwd_sw_enable"])
def test_explicit_empty_pfc_mask_replaces_a_nonempty_mask_and_preserves_the_other(key):
    port = {"pfc_enable": "3,5,7", "pfcwd_sw_enable": "3,5"}
    model = project({"PORT_QOS_MAP": {"Ethernet0": port}})
    patch = project({"PORT_QOS_MAP": {"Ethernet0": {key: ""}}})
    result = merge(patch, model)
    assert json.loads(translate("sonic", result))["PORT_QOS_MAP"]["Ethernet0"] == {**port, key: ""}
    assert json.loads(translate("sonic", model))["PORT_QOS_MAP"]["Ethernet0"] == port


def test_merge_uses_map_type_name_and_numeric_input():
    base = {
        "DSCP_TO_TC_MAP": {"LAB": {"0": "0", "46": "5"}},
        "TC_TO_QUEUE_MAP": {"LAB": {"0": "1"}},
    }
    patch = {"DSCP_TO_TC_MAP": {"LAB": {"46": "6"}}}
    model = merge(project(patch), project(base))
    base["DSCP_TO_TC_MAP"]["LAB"]["46"] = "6"
    assert json.loads(translate("sonic", model)) == base


@pytest.mark.parametrize("profile", sorted(set(PLATFORMS) - {"sonic"}))
def test_no_implicit_cross_platform_qos(profile):
    with pytest.raises(ConfigError):
        translate(profile, project({"DOT1P_TO_TC_MAP": {"LAB": {"7": "3"}}}))


@pytest.mark.parametrize(
    "bad",
    [
        {"DSCP_TO_TC_MAP": {"LAB": {}}},
        {"DSCP_TO_TC_MAP": {"bad name": {"1": "2"}}},
        {"DSCP_TO_TC_MAP": {"LAB": {"1": 2}}},
        {"DSCP_TO_TC_MAP": {"LAB": {"1": "02"}}},
        {"DSCP_TO_TC_MAP": {"LAB": {"01": "2"}}},
        {"TC_TO_QUEUE_MAP": {"LAB": {"4": ""}}},
        {"PORT_QOS_MAP": {"Ethernet0": {}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfc_enable": "3,3"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfcwd_sw_enable": "8"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfcwd_sw_enable": "1, 2"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"dscp_to_tc_map": "REDACTME"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"unsupported": "REDACTME"}}},
        {
            "PORT_QOS_MAP": {"Ethernet0": {"dscp_to_tc_map": "LAB"}},
            "TC_TO_DSCP_MAP": {"LAB": {"3": "2"}},
        },
    ],
)
def test_malformed_unknown_or_unresolved_mapping_cannot_be_silently_lost(bad):
    with pytest.raises(ConfigError) as error:
        project(bad)
    assert "REDACTME" not in str(error.value)


def test_a_qos_map_cannot_omit_its_entries():
    with pytest.raises(ConfigError):
        validate({ROOT: {"sonic-qos": {"qos-map": [{"kind": "dscp-to-tc", "name": "LAB"}]}}})
