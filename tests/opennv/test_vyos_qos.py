"""Bounded VyOS QoS policy, policing, and attachment coverage."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate, validate

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = json.loads((ROOT / "fixtures/research/vyos.json").read_text())
CASES = {
    row["id"]: row["native"]
    for row in RESEARCH
    if row["id"]
    in {
        "vyos-more-qos-limiter",
        "vyos-qos-priority-queue-dscp-ef",
        "vyos-qos-four-policy-interfaces",
    }
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_research_roundtrip(name):
    device = parse("vyos", CASES[name])
    assert "vyos-qos" in device["opennv-rosetta:device"]
    assert parse("vyos", translate("vyos", device)) == device


def test_limiter_ingress_and_priority_egress_are_checked():
    text = (
        "set qos policy limiter IN class 10 bandwidth 10mbit\n"
        "set qos policy limiter IN class 10 burst 256k\n"
        "set qos policy limiter IN default bandwidth 10mbit\n"
        "set qos policy limiter IN default burst 256k\n"
        "set qos interface eth1 ingress IN\n"
        "set qos policy priority-queue OUT class 1 match VOICE ip dscp EF\n"
        "set qos policy priority-queue OUT class 1 queue-type priority\n"
        "set qos policy priority-queue OUT default queue-type fair-queue\n"
        "set qos interface eth1 egress OUT\n"
    )
    model = parse("vyos", text)
    assert parse("vyos", translate("vyos", model)) == model


def test_priority_queue_rejects_class_id_above_documented_range():
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            next(row["native"] for row in RESEARCH if row["id"] == "vyos-more-qos-priority-match"),
        )


def test_priority_queue_requires_default_policy():
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            "set qos policy priority-queue LAB class 1 queue-type fair-queue\nset qos interface eth1 egress LAB",
        )


def test_default_fair_queue_policy_declaration_is_a_complete_documented_policy():
    text = "set qos policy fair-queue SFQ\nset qos interface eth2 egress SFQ\n"
    model = parse("vyos", text)
    assert model["opennv-rosetta:device"]["vyos-qos"]["policy"] == [
        {"name": "SFQ", "kind": "fair-queue"}
    ]
    assert parse("vyos", translate("vyos", model)) == model


def test_documented_cake_and_priority_boundaries_round_trip():
    text = (
        "set qos policy cake WAN bandwidth 100%\n"
        "set qos policy cake WAN flow-isolation blind\n"
        "set qos policy cake WAN flow-isolation-nat\n"
        "set qos policy cake WAN rtt 1000000000\n"
        "set qos policy cake WAN ack-filter\n"
        "set qos interface eth0 egress WAN\n"
        "set qos policy priority-queue OUT default queue-type drop-tail\n"
        "set qos policy priority-queue OUT class 7 match LAST ip dscp 63\n"
        "set qos policy priority-queue OUT class 7 queue-type random-detect\n"
        "set qos interface eth1 egress OUT\n"
    )
    model = parse("vyos", text)
    assert parse("vyos", translate("vyos", model)) == model


def test_fair_queue_hash_interval_pinned_u32_and_queue_limit_edges():
    for value in ("0", "10", "2147483647"):
        text = f"set qos policy fair-queue F hash-interval {value}\n"
        rendered = translate("vyos", parse("vyos", text))
        # A declaration is needed only when there are no explicit child settings.
        assert rendered == text
        assert parse("vyos", rendered) == parse("vyos", text)
    for text in (
        "set qos policy fair-queue F hash-interval 2147483648\n",
        "set qos policy fair-queue F queue-limit 128\n",
    ):
        with pytest.raises(ConfigError):
            parse("vyos", text)


@pytest.mark.parametrize(
    "text",
    [
        "set qos policy cake LAB bandwidth 0mbit",
        "set qos policy cake LAB flow-isolation nonsense",
        "set qos policy priority-queue P class 8 queue-type priority",
        "set qos policy limiter P class 4091 bandwidth 1mbit",
        "set qos policy fair-queue P hash-interval 2147483648",
        "set qos interface eth1 ingress CAKE",
        "set qos policy cake LAB bandwidth 10mbit\nset qos interface eth1 ingress LAB",
        "set qos policy cake LAB bandwidth 10mbit\nset qos interface eth1 egress LAB\nset qos interface eth1 egress OTHER",
    ],
)
def test_rejects_malformed_and_unresolved_controls(text):
    with pytest.raises(ConfigError):
        parse("vyos", text)


def test_model_profile_guard_and_closed_shape():
    device = parse("vyos", CASES["vyos-more-qos-limiter"])
    bad = json.loads(json.dumps(device))
    root = bad["opennv-rosetta:device"]
    root["vyos-qos"]["profile"] = "iosxe"
    with pytest.raises(ConfigError):
        validate(bad)
    bad = json.loads(json.dumps(device))
    bad["opennv-rosetta:device"]["vyos-qos"]["untyped"] = "set qos anything"
    with pytest.raises(ConfigError):
        validate(bad)


@pytest.mark.parametrize(
    "case",
    ["vyos-qos-cake-fq-policy", "vyos-qos-fair-queue-policy", "vyos-more-qos-priority-match"],
)
def test_retain_historical_invalid_assumptions(case):
    with pytest.raises(ConfigError):
        parse("vyos", next(r["native"] for r in RESEARCH if r["id"] == case))


@pytest.mark.parametrize(
    "suffix",
    [
        "cake C rtt 0",
        "cake C rtt 1000000001",
        "cake C bandwidth 101%",
        "cake C bandwidth 1.2gbit",
        "cake C bandwidth 2mbps",
        "cake C flow-isolation nat",
        "cake C ack-filter filter",
        "fair-queue C queue-limit 128",
        "limiter C default burst 3k",
        "limiter C class 20 burst 2k",
        "limiter C class 1 exceed drop",
        "limiter C class 1 bandwidth 0%",
    ],
)
def test_reject_wrong_units_and_incomplete_policies(suffix):
    with pytest.raises(ConfigError):
        parse("vyos", "set qos policy " + suffix)


@pytest.mark.parametrize(
    "suffix",
    [
        "cake C rtt 1000000000",
        "cake C rtt 1",
        "cake C bandwidth 100%",
        "cake C bandwidth 1tbit",
        "cake C bandwidth 1",
        "cake C ack-filter",
        "cake C flow-isolation-nat",
        "fair-queue C hash-interval 0",
        "fair-queue C queue-limit 127",
        "fair-queue C hash-interval 2147483647",
    ],
)
def test_pinned_bounds(suffix):
    text = "set qos policy " + suffix + "\n"
    model = parse("vyos", text)
    assert parse("vyos", translate("vyos", model)) == model


def test_limiter_preserves_suffix_and_class_actions():
    text = """set qos policy limiter DATA default bandwidth 100mbit
set qos policy limiter DATA default burst 1mb
set qos policy limiter DATA default exceed continue
set qos policy limiter DATA class 2 bandwidth 50mbit
set qos policy limiter DATA class 2 burst 256k
set qos policy limiter DATA class 2 exceed drop
set qos policy limiter DATA class 2 match STREAM ip dscp AF11
set qos interface eth0 ingress DATA
"""
    model = parse("vyos", text)
    assert translate("vyos", model) == text
    for target in ("ios", "iosxe", "iosxe_sdwan", "eos", "nxos", "iosxr", "sonic"):
        with pytest.raises(ConfigError):
            translate(target, model)


@pytest.mark.parametrize("family", ["ip", "ipv6"])
@pytest.mark.parametrize("value", ["0", "46", "63", "AF41", "CS1", "EF", "default", "lowdelay"])
def test_vyos_ds_field_case_and_number_preserved(family, value):
    text = f"""set qos policy priority-queue VOICES default queue-type drop-tail
set qos policy priority-queue VOICES class 2 match VIP {family} dscp {value}
set qos policy priority-queue VOICES class 2 queue-type fair-queue
set qos interface eth1 egress VOICES
"""
    model = parse("vyos", text)
    row = model["opennv-rosetta:device"]["vyos-qos"]["policy"][0]["vyos-qos-class"][0][
        "vyos-qos-match"
    ][0]
    assert row["value"] == (int(value) if value.isdigit() else value)
    assert translate("vyos", model) == text


@pytest.mark.parametrize("value", ["64", "01", "ef", "cs1", "AF44", "CS0", "-1"])
def test_reject_out_of_schema_dscp(value):
    text = f"set qos policy limiter RESTRICT class 1 bandwidth 10mbit\nset qos policy limiter RESTRICT class 1 match VIP ip dscp {value}\n"
    with pytest.raises(ConfigError):
        parse("vyos", text)


def test_existing_vyos_policy_must_be_reviewed_as_a_unit():
    from opennv_rosetta.model import merge

    text = CASES["vyos-qos-four-policy-interfaces"]
    running = parse("vyos", text)
    new = parse("vyos", text.replace("ip dscp EF", "ip dscp AF11"))
    assert running != new
    assert merge(running, running) == running
    with pytest.raises(ConfigError, match="vyos-qos"):
        merge(new, running)
