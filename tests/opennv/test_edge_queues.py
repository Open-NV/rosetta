"""Profile-specific hardware queue checks for IOS XR QoS and VyOS rings."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate
from opennv_rosetta.native import inspect
from opennv_rosetta.qos import Projection
from opennv_rosetta.qos import render as render_qos
from opennv_rosetta.qos import validate as validate_qos

ROOT_DIR = Path(__file__).parents[2]


def fixture(path, identifier):
    return next(row for row in json.loads((ROOT_DIR / path).read_text()) if row["id"] == identifier)


def qos_project(profile, native):
    projection = Projection(profile)
    unconsumed = [
        stmt.command
        for stmt in inspect(profile, native).statements
        if not projection.consume(stmt) and stmt.command not in {"!", "commit"}
    ]
    assert not unconsumed
    return projection


def test_vyos_hardware_and_virtio_ring_examples_round_trip():
    for path, identifier in (
        ("fixtures/hardware/vyos.json", "vyos-ethernet-ring-buffers"),
        ("fixtures/research/vyos.json", "vyos-rings-virtio-128"),
    ):
        row = fixture(path, identifier)
        candidate = parse("vyos", row["native"])
        assert parse("vyos", translate("vyos", candidate)) == candidate
        assert candidate[ROOT]["edge-queues"]["profile"] == "vyos"


def test_xr_wred_hardware_example_uses_policy_action_shape():
    row = fixture("fixtures/hardware/iosxr.json", "iosxr-asr9k-dscp-thresholds")
    candidate = parse("iosxr", row["native"])
    data = candidate[ROOT]["qos"]
    validate_qos(data)
    validate(candidate)
    action = data["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0]
    assert action == {
        "kind": "wred-dscp-threshold",
        "dscp-entry": [
            {
                "value": "1",
                "minimum": 1000,
                "minimum-unit": "packets",
                "maximum": 2000,
                "maximum-unit": "packets",
            }
        ],
    }
    assert parse("iosxr", translate("iosxr", candidate)) == candidate


def test_xr_wred_can_coexist_with_other_policy_actions_and_distinct_dscp_values():
    native = """policy-map LAB-DROP
 class class-default
  shape average percent 25
  random-detect dscp 10 1000 packets 4000 packets
  random-detect dscp 46 512 bytes 2048 bytes
 end-class
end-policy-map
"""
    data = qos_project("iosxr", native).data()
    validate_qos(data)
    actions = data["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"]
    assert [action["kind"] for action in actions] == [
        "shape-percent",
        "wred-dscp-threshold",
    ]
    assert actions[1]["dscp-entry"] == [
        {
            "value": "10",
            "minimum": 1000,
            "minimum-unit": "packets",
            "maximum": 4000,
            "maximum-unit": "packets",
        },
        {
            "value": "46",
            "minimum": 512,
            "minimum-unit": "bytes",
            "maximum": 2048,
            "maximum-unit": "bytes",
        },
    ]
    rendered = render_qos("iosxr", data)
    assert "shape average percent 25" in rendered
    assert qos_project("iosxr", rendered).data() == data


def test_xr_duplicate_dscp_threshold_accepts_no_numeric_alias_duplicate():
    native = """policy-map LAB-DROP
 class class-default
  random-detect dscp 10 100 packets 200 packets
  random-detect dscp af11 200 packets 400 packets
 end-class
end-policy-map
"""
    projection = Projection("iosxr")
    with pytest.raises(ConfigError):
        for stmt in inspect("iosxr", native).statements:
            projection.consume(stmt)


def test_iosxe_wred_and_queue_limit_actions_are_unique_per_normalized_dscp():
    for syntax, duplicate in (
        ("random-detect dscp 10 percent 20 80", "random-detect dscp af11 percent 30 90"),
        ("queue-limit dscp 10 percent 50", "queue-limit dscp af11 percent 70"),
    ):
        native = "policy-map LAB\n class class-default\n  " + syntax + "\n  " + duplicate + "\n"
        projection = Projection("iosxe")
        with pytest.raises(ConfigError):
            for stmt in inspect("iosxe", native).statements:
                projection.consume(stmt)


def test_ring_schema_and_wred_thresholds_reject_invalid_values():
    candidate = {
        ROOT: {
            "edge-queues": {
                "profile": "vyos",
                "vyos-ring-buffer": [{"interface": "eth0", "rx": 128, "tx": 128}],
            }
        }
    }
    validate(candidate)
    for value in (79, 16385):
        bad = json.loads(json.dumps(candidate))
        bad[ROOT]["edge-queues"]["vyos-ring-buffer"][0]["rx"] = value
        with pytest.raises(ConfigError):
            validate(bad)

    invalid = {
        "profile": "iosxr",
        "qos-class-map": [],
        "qos-policy-map": [
            {
                "name": "P",
                "policy-type": "class-based",
                "qos-policy-class": [
                    {
                        "name": "C",
                        "qos-action": [
                            {
                                "kind": "wred-dscp-threshold",
                                "dscp-entry": [
                                    {
                                        "value": "10",
                                        "minimum": 200,
                                        "minimum-unit": "packets",
                                        "maximum": 100,
                                        "maximum-unit": "packets",
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        ],
        "qos-service-policy-binding": [],
        "qos-interface-setting": [],
    }
    with pytest.raises(ConfigError):
        validate_qos(invalid)


@pytest.mark.parametrize(
    "profile,feature,minimum",
    [
        ("ios", "qos", 3),
        ("iosxe", "qos", 5),
        ("iosxe_sdwan", "qos", 3),
        ("nxos", "qos", 7),
        ("iosxr", "qos", 12),
        ("eos", "dc-queues", 6),
        ("vyos", "edge-queues", 5),
    ],
)
def test_all_queue_research_examples_round_trip(profile, feature, minimum):
    rows = [
        row
        for row in json.loads((ROOT_DIR / f"fixtures/research/{profile}.json").read_text())
        if row["feature"] == "buffers-and-wred"
    ]
    assert len(rows) >= minimum
    for row in rows:
        candidate = parse(profile, row["native"])
        data = candidate[ROOT][feature]
        if feature == "qos":
            validate_qos(data)
        validate(candidate)
        assert parse(profile, translate(profile, candidate)) == candidate


@pytest.mark.parametrize(
    "unit", [None, "bytes", "gbytes", "kbytes", "mbytes", "ms", "packets", "us"]
)
def test_xr_wred_threshold_units_and_implicit_packet_default_round_trip(unit):
    unit_text = f" {unit}" if unit else ""
    native = (
        "policy-map LAB-UNIT\n class class-default\n"
        f"  random-detect dscp 12 100{unit_text} 200{unit_text}\n end-class\nend-policy-map\n"
    )
    candidate = parse("iosxr", native)
    entry = candidate[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0][
        "dscp-entry"
    ][0]
    assert entry["minimum-unit"] == (unit or "packets")
    assert parse("iosxr", translate("iosxr", candidate)) == candidate


def test_wred_dscp_entries_require_mode_and_reject_alias_duplicates():
    without_mode = """policy-map LAB
 class class-default
  random-detect dscp af11 percent 10 40
"""
    with pytest.raises(ConfigError):
        validate_qos(qos_project("iosxe", without_mode).data())

    with_mode = """policy-map LAB
 class class-default
  random-detect dscp-based
  random-detect dscp af11 percent 10 40
  random-detect dscp 10 percent 20 60
"""
    with pytest.raises(ConfigError):
        qos_project("iosxe", with_mode)


def test_nested_dscp_entry_shape_is_validated():
    candidate = parse(
        "iosxr",
        """policy-map LAB
 class class-default
  random-detect dscp 10 100 packets 200 packets
end-policy-map
""",
    )
    action = candidate[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0]
    action["dscp-entry"].append(
        {
            "value": "af11",
            "minimum": 300,
            "minimum-unit": "packets",
            "maximum": 400,
            "maximum-unit": "packets",
        }
    )
    with pytest.raises(ConfigError):
        validate(candidate)
