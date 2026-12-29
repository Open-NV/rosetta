"""SONiC lossless QoS maps, scheduler bindings, and priority masks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

RESEARCH = Path(__file__).resolve().parents[2] / "fixtures/research/sonic.json"
CASES = json.loads(RESEARCH.read_text())
PRIORITY_MAPS = {
    "TC_TO_PRIORITY_GROUP_MAP": ("tc-to-pg", 15, 7),
    "PFC_PRIORITY_TO_PRIORITY_GROUP_MAP": ("pfc-to-pg", 7, 7),
    "MAP_PFC_PRIORITY_TO_QUEUE": ("pfc-to-queue", 7, 7),
    "DSCP_TO_FC_MAP": ("dscp-to-fc", 63, 7),
    "MPLS_TC_TO_TC_MAP": ("mpls-tc-to-tc", 7, 15),
}


def project(data):
    return parse("sonic", json.dumps(data))


def research_case(name):
    return json.loads(next(case["native"] for case in CASES if case["id"] == name))


@pytest.mark.parametrize(
    "case_id",
    [
        "sonic-fabric-tc-pg-global",
        "sonic-fabric-tc-pg-ethernet0",
        "sonic-fabric-pfc-queue-global",
        "sonic-fabric-pfc-queue-ethernet0",
        "sonic-fabric-pfc-pg-global",
        "sonic-fabric-pfc-pg-ethernet0",
        "sonic-fabric-dscp-fc-sparse",
        "sonic-fabric-dscp-fc-dense",
        "sonic-fabric-mpls-tc-sparse",
        "sonic-fabric-mpls-tc-dense",
        "sonic-fabric-schedule-byte-rate",
        "sonic-fabric-schedule-packet-rate",
        "sonic-fabric-flow-omitted",
        "sonic-fabric-flow-paused",
        "sonic-fabric-flow-watchdog",
        "sonic-fabric-flow-clear",
        "sonic-fabric-flow-two-ports",
        "sonic-fabric-flow-override",
    ],
)
def test_fabric_priority_and_scheduler_cases_round_trip(case_id):
    native = research_case(case_id)
    model = project(native)
    assert json.loads(translate("sonic", model)) == native


@pytest.mark.parametrize("table,spec", PRIORITY_MAPS.items())
def test_new_map_domains_accept_both_endpoints(table, spec):
    kind, source_max, target_max = spec
    data = {table: {"Lab": {"0": "0", str(source_max): str(target_max)}}}
    model = project(data)
    assert model[ROOT]["sonic-qos"]["qos-map"] == [
        {
            "kind": kind,
            "name": "Lab",
            "map-entry": [
                {"input": 0, "output": 0},
                {"input": source_max, "output": target_max},
            ],
        }
    ]
    assert json.loads(translate("sonic", model)) == data
    for source, target in ((source_max + 1, 0), (0, target_max + 1)):
        with pytest.raises(ConfigError):
            project({table: {"Lab": {str(source): str(target)}}})


@pytest.mark.parametrize(
    "table,source,target",
    [
        ("TC_TO_PRIORITY_GROUP_MAP", "01", "1"),
        ("TC_TO_PRIORITY_GROUP_MAP", "1", "08"),
        ("PFC_PRIORITY_TO_PRIORITY_GROUP_MAP", "8", "0"),
        ("PFC_PRIORITY_TO_PRIORITY_GROUP_MAP", "1", "8"),
        ("MAP_PFC_PRIORITY_TO_QUEUE", "-1", "0"),
        ("MAP_PFC_PRIORITY_TO_QUEUE", "1", "10"),
        ("DSCP_TO_FC_MAP", "64", "0"),
        ("DSCP_TO_FC_MAP", "1", "8"),
        ("MPLS_TC_TO_TC_MAP", "8", "0"),
        ("MPLS_TC_TO_TC_MAP", "1", "16"),
    ],
)
def test_priority_map_invalid_numeric_ranges_and_spellings_fail(table, source, target):
    with pytest.raises(ConfigError):
        project({table: {"Lab": {source: target}}})


@pytest.mark.parametrize(
    "value",
    [None, 1, True, [], {}, "", "x", "01", "-1", "16"],
)
def test_priority_maps_reject_bad_map_shapes_and_value_types(value):
    # A map row is an object of canonical decimal-string input/output pairs.
    for table in PRIORITY_MAPS:
        with pytest.raises(ConfigError):
            project({table: {"Lab": value}})


@pytest.mark.parametrize(
    "binding,table",
    [
        ("tc_to_pg_map", "TC_TO_PRIORITY_GROUP_MAP"),
        ("pfc_to_pg_map", "PFC_PRIORITY_TO_PRIORITY_GROUP_MAP"),
        ("pfc_to_queue_map", "MAP_PFC_PRIORITY_TO_QUEUE"),
    ],
)
def test_new_priority_map_bindings_resolve_same_kind_only(binding, table):
    native = {"PORT_QOS_MAP": {"global": {binding: "Lab"}}, table: {"Lab": {"0": "0"}}}
    assert json.loads(translate("sonic", project(native))) == native
    wrong = next(t for t in PRIORITY_MAPS if t != table)
    with pytest.raises(ConfigError):
        project({"PORT_QOS_MAP": {"global": {binding: "Lab"}}, wrong: {"Lab": {"0": "0"}}})
    with pytest.raises(ConfigError):
        project({"PORT_QOS_MAP": {"global": {binding: "Missing"}}, table: {"Lab": {"0": "0"}}})


@pytest.mark.parametrize(
    "bad",
    [
        {"PORT_QOS_MAP": {"Ethernet0": {}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"tc_to_pg_map": "Absent"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfc_to_pg_map": "Absent"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfc_to_queue_map": "Absent"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"scheduler": 3}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfc_to_pg_map": ["Lab"]}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfc_enable": [1, 2]}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfc_enable": "1,1"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfc_enable": "8"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfcwd_sw_enable": "1, 2"}}},
        {"PORT_QOS_MAP": {"Ethernet0": {"pfcwd_sw_enable": "0,1,2,3,4,5,6,7,0"}}},
    ],
)
def test_bad_priority_binding_or_mask_is_rejected(bad):
    with pytest.raises(ConfigError):
        project(bad)


def test_scheduler_binding_round_trips_and_requires_scheduler_target_and_port():
    native = research_case("sonic-fabric-schedule-byte-rate")
    model = project(native)
    assert json.loads(translate("sonic", model)) == native
    missing_scheduler = dict(native)
    missing_scheduler.pop("SCHEDULER")
    checked = check_device("sonic", json.dumps(missing_scheduler))
    assert not checked.passed_offline_checks
    assert any(issue.code == "sonic-qos-scheduler" for issue in checked.candidate.unresolved)
    dangling_scheduler = json.loads(json.dumps(native))
    dangling_scheduler["SCHEDULER"] = {
        "Other": {"cir": "1000000", "cbs": "32000", "meter_type": "bytes"}
    }
    checked = check_device("sonic", json.dumps(dangling_scheduler))
    assert not checked.passed_offline_checks
    assert any(issue.code == "sonic-qos-scheduler" for issue in checked.candidate.unresolved)
    missing_port = dict(native)
    missing_port.pop("PORT")
    checked = check_device("sonic", json.dumps(missing_port))
    assert not checked.passed_offline_checks
    assert any(issue.code == "sonic-qos-port" for issue in checked.candidate.unresolved)


def test_masks_preserve_empty_presence_and_distinct_priorities_after_merge():
    base = research_case("sonic-fabric-flow-watchdog")
    patch = {"PORT_QOS_MAP": {"Ethernet0": {"pfc_enable": "", "pfcwd_sw_enable": "2,7"}}}
    merged = merge(project(patch), project(base))
    expected = json.loads(json.dumps(base))
    expected["PORT_QOS_MAP"]["Ethernet0"]["pfc_enable"] = ""
    expected["PORT_QOS_MAP"]["Ethernet0"]["pfcwd_sw_enable"] = "2,7"
    assert json.loads(translate("sonic", merged)) == expected
    qos = merged[ROOT]["sonic-qos"]["qos-binding"][0]
    assert qos["pfc-priority"] == {}
    assert qos["watchdog-priority"] == {"priority": [2, 7]}


def test_manual_bad_priority_projection_fails_validation_and_render():
    model = project(research_case("sonic-fabric-tc-pg-global"))
    qos = model[ROOT]["sonic-qos"]
    qos["qos-map"][0]["map-entry"][0]["output"] = 8
    with pytest.raises(ConfigError):
        validate(model)
    with pytest.raises(ConfigError):
        translate("sonic", model)


def test_priority_bindings_emit_headroom_and_queue_capability_review_flags():
    native = research_case("sonic-fabric-flow-watchdog")
    checked = check_device("sonic", json.dumps(native))
    assert not checked.passed_offline_checks
    assert "sonic-qos-priority-headroom-and-pause-review-required" in checked.candidate.issues
    assert "sonic-qos-egress-queue-capability-review-required" in checked.candidate.issues


def test_interface_address_alone_cannot_satisfy_the_physical_port_reference():
    db = research_case("sonic-fabric-schedule-byte-rate")
    del db["PORT"]
    db["INTERFACE"] = {"Ethernet0|192.0.2.1/30": {}}
    checked = check_device("sonic", json.dumps(db))
    assert any(issue.code == "sonic-qos-port" for issue in checked.candidate.unresolved)


def test_bound_scheduler_key_uses_the_same_name_domain_as_its_definition():
    db = research_case("sonic-fabric-schedule-byte-rate")
    name = "edge." + "q" * 59
    db["SCHEDULER"] = {name: next(iter(db["SCHEDULER"].values()))}
    db["PORT_QOS_MAP"]["Ethernet0"]["scheduler"] = name
    assert json.loads(translate("sonic", project(db))) == db
    assert not check_device("sonic", json.dumps(db)).candidate.unresolved
