"""Offline validation of SONiC high-frequency telemetry CONFIG_DB."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.sonic_hft import issues, validate

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = [
    case
    for case in json.loads((ROOT / "fixtures/research/sonic.json").read_text(encoding="utf-8"))
    if case["id"].startswith("sonic-hft-")
]
SOURCE = "https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-high-frequency-telemetry.yang"


@pytest.mark.parametrize("case", FIXTURES, ids=lambda case: case["id"])
def test_fixture_is_valid_and_roundtrips_exact_config_db(case):
    assert case["feature"] == "sonic-high-frequency-telemetry"
    assert case["source"] == SOURCE
    data = json.loads(case["native"])
    result = parse("sonic", case["native"])
    assert "sonic-hft" in result["opennv-rosetta:device"]
    assert json.loads(translate("sonic", result)) == data


def sample():
    return {
        "profile": "sonic",
        "hft-profile": [{"name": "fast", "stream-state": "enabled", "poll-interval": 100}],
        "hft-group": [
            {
                "profile-name": "fast",
                "group-name": "PORT",
                "object-names": ["Ethernet0"],
                "object-counters": ["IF_IN_OCTETS"],
            }
        ],
    }


@pytest.mark.parametrize(
    "counter,group",
    [
        ("IF_IN_OCTETS", "PORT"),
        ("DROPPED_PACKETS", "BUFFER_POOL"),
        ("WATERMARK_BYTES", "INGRESS_PRIORITY_GROUP"),
        ("WRED_ECN_MARKED_PACKETS", "QUEUE"),
    ],
)
def test_group_counter_allowlists_are_distinct(counter, group):
    data = sample()
    row = data["hft-group"][0]
    row["group-name"] = group
    row["object-names"] = [
        "Ethernet0"
        if group == "PORT"
        else ("Ethernet0|0" if group in {"QUEUE", "INGRESS_PRIORITY_GROUP"} else "pool0")
    ]
    row["object-counters"] = [counter]
    validate(data)


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["hft-group"][0].update({"profile-name": "missing"}),
        lambda d: d["hft-group"][0].update({"group-name": "ASIC"}),
        lambda d: d["hft-group"][0].update({"object-counters": ["WATERMARK_BYTES"]}),
        lambda d: d["hft-group"][0].update({"object-names": ["Ethernet1|0"]}),
        lambda d: d["hft-profile"][0].update({"poll-interval": True}),
        lambda d: d["hft-profile"][0].update({"otel-certs": "inline-secret"}),
        lambda d: d["hft-profile"][0].update({"otel-endpoint": "collector.example.invalid"}),
        lambda d: d["hft-profile"][0].update(
            {"otel-endpoint": "user:secret@collector.example.invalid:4318"}
        ),
    ],
)
def test_invalid_rows_fail_closed(change):
    data = sample()
    change(data)
    with pytest.raises(ConfigError):
        validate(data)


def test_review_codes_cover_ethernet_asic_and_insecure_endpoint():
    data = sample()
    data["hft-profile"][0]["otel-endpoint"] = "collector.example.invalid:4318"
    data["hft-group"].append(
        {
            "profile-name": "fast",
            "group-name": "QUEUE",
            "object-names": ["Ethernet0|0"],
            "object-counters": ["PACKETS"],
        }
    )
    found = issues(data)
    assert "sonic-high-frequency-telemetry-ethernet-counter-support-review-required" in found
    assert "sonic-high-frequency-telemetry-asic-object-counter-support-review-required" in found
    assert "sonic-high-frequency-telemetry-insecure-endpoint-review-required" in found


def test_zero_poll_interval_is_valid_but_flagged_for_review():
    data = sample()
    data["hft-profile"][0]["poll-interval"] = 0
    assert "sonic-high-frequency-telemetry-zero-interval-review-required" in issues(data)
