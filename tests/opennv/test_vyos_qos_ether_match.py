"""Typed, lossless Ethernet match coverage for VyOS QoS classes."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate, validate

PRIORITY = """set qos policy priority-queue EDGE default queue-type drop-tail
set qos policy priority-queue EDGE class 1 match SRC ether source 02:00:00:00:00:11
set qos policy priority-queue EDGE class 1 match DST ether destination aa:bb:cc:dd:ee:ff
set qos policy priority-queue EDGE class 1 match V4 ip dscp EF
set qos policy priority-queue EDGE class 1 match V6 ipv6 dscp CS6
set qos policy priority-queue EDGE class 1 queue-type fair-queue
set qos interface eth0 egress EDGE
"""


def test_ethernet_and_family_scoped_dscp_matches_round_trip_in_order():
    model = parse("vyos", PRIORITY)
    policy = model["opennv-rosetta:device"]["vyos-qos"]["policy"][0]
    assert policy["vyos-qos-class"][0]["vyos-qos-match"] == [
        {"name": "SRC", "ether-source": "02:00:00:00:00:11"},
        {"name": "DST", "ether-destination": "aa:bb:cc:dd:ee:ff"},
        {"name": "V4", "family": "ip", "field": "dscp", "value": "EF"},
        {"name": "V6", "family": "ipv6", "field": "dscp", "value": "CS6"},
    ]
    assert translate("vyos", model) == PRIORITY
    assert parse("vyos", translate("vyos", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        "set qos policy priority-queue P default queue-type drop-tail\n"
        "set qos policy priority-queue P class 1 match SRC ether source 02:00:00:00:00:01\n",
        "set qos policy limiter P class 1 bandwidth 1mbit\n"
        "set qos policy limiter P class 1 match SRC ether destination 02:00:00:00:00:02\n",
        "set qos policy cake C bandwidth 20mbit\n"
        "set qos policy cake C flow-isolation triple-isolate\n"
        "set qos policy cake C rtt 100\n"
        "set qos policy cake C ack-filter aggressive\n"
        "set qos interface eth1 egress C\n",
        "set qos policy fair-queue F queue-limit 127\n"
        "set qos policy fair-queue F hash-interval 10\n"
        "set qos interface eth1 egress F\n",
    ],
)
def test_supported_variants_round_trip(native):
    model = parse("vyos", native)
    assert parse("vyos", translate("vyos", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        "set qos policy priority-queue P class 1 match SRC ether source 2:00:00:00:00:01\n",
        "set qos policy priority-queue P class 1 match SRC ether source 02-00-00-00-00-01\n",
        "set qos policy priority-queue P class 1 match SRC ether protocol ip\n",
        "set qos policy priority-queue P class 1 match SRC eth source 02:00:00:00:00:01\n",
        "set qos policy priority-queue P class 1 match SRC ether source 02:00:00:00:00:01\n"
        "set qos policy priority-queue P class 1 match SRC ether destination 02:00:00:00:00:02\n",
    ],
)
def test_unsupported_or_ambiguous_ethernet_match_forms_are_rejected(native):
    with pytest.raises(ConfigError):
        parse("vyos", native)


def test_public_model_rejects_mixed_match_shapes_and_invalid_mac():
    model = parse("vyos", PRIORITY)
    invalids = []
    mixed = json.loads(json.dumps(model))
    match = mixed["opennv-rosetta:device"]["vyos-qos"]["policy"][0]["vyos-qos-class"][0][
        "vyos-qos-match"
    ][0]
    match["family"] = "ip"
    invalids.append(mixed)
    malformed = json.loads(json.dumps(model))
    match = malformed["opennv-rosetta:device"]["vyos-qos"]["policy"][0]["vyos-qos-class"][0][
        "vyos-qos-match"
    ][0]
    match["ether-source"] = "not-a-mac"
    invalids.append(malformed)
    for candidate in invalids:
        with pytest.raises(ConfigError):
            validate(candidate)


def test_historical_rejections_remain_fail_closed():
    for native in (
        "set qos policy cake LAB-CAKE bandwidth 20mbit\n"
        "set qos policy cake LAB-CAKE flow-isolation dual-src-host\n"
        "set qos policy cake LAB-CAKE rtt 100ms\n"
        "set qos policy cake LAB-CAKE ack-filter aggressive\n",
        "set qos policy fair-queue LAB-FAIR queue-limit 1024\n"
        "set qos policy fair-queue LAB-FAIR hash-interval 10\n",
        "set qos policy priority-queue LAB-PRIO class 10 match 10 ip dscp ef\n"
        "set qos policy priority-queue LAB-PRIO class 10 queue-type priority\n",
    ):
        with pytest.raises(ConfigError):
            parse("vyos", native)


def test_documented_research_variations_are_accepted_without_promoting_old_failures():
    rows = json.loads(
        (Path(__file__).resolve().parents[2] / "fixtures/research/vyos.json").read_text()
    )
    expected = {
        "vyos-qos-priority-ethernet-and-dscp-match",
        "vyos-qos-cake-integer-rtt-and-options",
        "vyos-qos-fair-queue-pinned-boundaries",
    }
    selected = {row["id"]: row for row in rows if row["id"] in expected}
    assert set(selected) == expected
    for row in selected.values():
        model = parse("vyos", row["native"])
        assert parse("vyos", translate("vyos", model)) == model
    for case in (
        "vyos-qos-cake-fq-policy",
        "vyos-qos-fair-queue-policy",
        "vyos-more-qos-priority-match",
    ):
        row = next(item for item in rows if item["id"] == case)
        with pytest.raises(ConfigError):
            parse("vyos", row["native"])
