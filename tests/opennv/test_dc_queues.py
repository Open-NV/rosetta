import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate, validate

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "profile,fixture_id,source",
    [
        ("nxos", "nxos-n9k-wred-queue-policy", "hardware"),
        ("nxos", "nxos-queue-wred-256", "research"),
        ("eos", "eos-hw-egress-queue-ecn-delay-threshold", "hardware"),
        ("eos", "eos-queue-ecn-delay-mixed-units-one-port", "research"),
    ],
)
def test_hardware_research_roundtrip(profile, fixture_id, source):
    path = ROOT / f"fixtures/{source}/{profile}.json"
    rows = json.loads(path.read_text())
    native = next(row["native"] for row in rows if row["id"] == fixture_id)
    device = parse(profile, native)
    key = "qos" if profile == "nxos" else "dc-queues"
    assert key in device["opennv-rosetta:device"]
    assert parse(profile, translate(profile, device)) == device


def test_eos_same_interface_preserves_queue_ids_and_mixed_units():
    text = (
        "interface Ethernet1\n tx-queue 3\n  random-detect ecn delay threshold 33 milliseconds\n"
        " tx-queue 4\n  random-detect ecn delay threshold 450 microseconds"
    )
    device = parse("eos", text)
    model = device["opennv-rosetta:device"]["dc-queues"]
    assert model["interface"][0]["queue"] == [
        {"id": 3, "ecn-delay": 33, "ecn-delay-unit": "milliseconds"},
        {"id": 4, "ecn-delay": 450, "ecn-delay-unit": "microseconds"},
    ]
    assert parse("eos", translate("eos", device)) == device


@pytest.mark.parametrize(
    "profile,text",
    [
        (
            "nxos",
            "policy-map type queuing LAB\n class type queuing c-out-q1\n  random-detect minimum-threshold 200 kbytes maximum-threshold 100 kbytes drop-probability 50",
        ),
        (
            "nxos",
            "policy-map type queuing LAB\n class type queuing c-out-q1\n  random-detect minimum-threshold 1 bytes maximum-threshold 2 kbytes drop-probability 50",
        ),
        (
            "eos",
            "interface Ethernet1\n tx-queue 3\n  random-detect ecn delay threshold 4295 milliseconds",
        ),
        (
            "eos",
            "interface Ethernet1\n tx-queue 3\n  random-detect ecn delay threshold 0 microseconds",
        ),
        ("eos", "interface Ethernet1\n tx-queue 3\n  random-detect ecn delay threshold 10 seconds"),
    ],
)
def test_invalid_queue_thresholds_fail_closed(profile, text):
    with pytest.raises(ConfigError):
        parse(profile, text)


def test_closed_model_rejects_untyped_fields():
    native = "interface Ethernet1\n tx-queue 3\n  random-detect ecn delay threshold 33 milliseconds"
    device = parse("eos", native)
    root = device["opennv-rosetta:device"]["dc-queues"]
    root["interface"][0]["queue"][0]["extra"] = "lost if ignored"
    with pytest.raises(ConfigError):
        validate(device)


def test_nxos_wred_and_shaping_share_qos_policy_roundtrip():
    text = (
        "policy-map type queuing LAB\n class type queuing c-out-q1\n"
        "  bandwidth percent 20\n"
        "  random-detect minimum-threshold 100 kbytes maximum-threshold 200 kbytes drop-probability 90"
    )
    device = parse("nxos", text)
    action = device["opennv-rosetta:device"]["qos"]["qos-policy-map"][0]["qos-policy-class"][0][
        "qos-action"
    ]
    assert {row["kind"] for row in action} == {"bandwidth-percent", "wred"}
    assert parse("nxos", translate("nxos", device)) == device


@pytest.mark.parametrize(
    "text",
    [
        "policy-map type queuing LAB\n class type queuing c-out-q1\n  random-detect minimum-threshold 100 kbytes maximum-threshold 200 kbytes drop-probability 90\npolicy-map type queuing LAB\n class type queuing c-out-q2\n  random-detect minimum-threshold 100 kbytes maximum-threshold 200 kbytes drop-probability 90",
        "policy-map type queuing LAB\n class type queuing c-out-q1\n  description child\n   random-detect minimum-threshold 100 kbytes maximum-threshold 200 kbytes drop-probability 90",
        "policy-map type queuing LAB\n class type queuing c-out-q1\n  random-detect minimum-threshold 100 kbytes maximum-threshold 200 kbytes drop-probability 90\n class type queuing c-out-q1\n  random-detect minimum-threshold 200 kbytes maximum-threshold 400 kbytes drop-probability 90",
    ],
)
def test_nxos_duplicate_policy_or_wrong_wred_ancestry_fails(text):
    with pytest.raises(ConfigError):
        parse("nxos", text)


def test_eos_dangling_queue_header_fails():
    with pytest.raises(ConfigError):
        parse("eos", "interface Ethernet1\n tx-queue 3")


@pytest.mark.parametrize(
    "text",
    [
        "interface Ethernet1\n random-detect ecn delay threshold 33 milliseconds",
        "interface Port-Channel1\n tx-queue 3\n  random-detect ecn delay threshold 33 milliseconds",
    ],
)
def test_eos_wrong_queue_ancestry_or_non_ethernet_parent_fails(text):
    with pytest.raises(ConfigError):
        parse("eos", text)


def test_omitted_probability_stays_absent_from_the_nxos_policy():
    case = next(
        row
        for row in json.loads((ROOT / "fixtures/research/nxos.json").read_text())
        if row["id"] == "nxos-qos-wred"
    )
    data = parse("nxos", case["native"])
    action = data["opennv-rosetta:device"]["qos"]["qos-policy-map"][0]["qos-policy-class"][0][
        "qos-action"
    ][0]
    assert action == {"kind": "wred", "nx-minimum": 10, "nx-maximum": 1000, "nx-unit": "bytes"}
    rendered = translate("nxos", data)
    assert "drop-probability" not in rendered and parse("nxos", rendered) == data
    for invalid in (0, 101, None, True):
        action["nx-drop-probability"] = invalid
        with pytest.raises(ConfigError):
            translate("nxos", data)
