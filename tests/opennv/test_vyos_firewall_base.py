"""Focused offline coverage for the VyOS IPv4/IPv6 base firewall subset."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_firewall_base import Projection, render
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).parents[2]
IDS = {
    "vyos-firewall-input",
    "vyos-more-icmp-input-rate",
    "vyos-more-control-plane-limit",
    "vyos-more-qos-mark-dscp",
    "vyos-phase3-ipv4-base-chain-acl",
    "vyos-phase3-ipv6-base-chain-acl",
}


def _cases():
    rows = json.loads((BASE / "fixtures/research/vyos.json").read_text())
    return {row["id"]: row for row in rows if row["id"] in IDS}


def test_existing_base_firewall_examples_are_typed_and_round_trip():
    cases = _cases()
    assert set(cases) == IDS
    for case in cases.values():
        require_valid(case["native"])
        model = parse("vyos", case["native"])
        assert "vyos-firewall-base" in model[ROOT]
        rendered = translate("vyos", model)
        require_valid(rendered)
        assert parse("vyos", rendered) == model


def test_input_rate_state_forward_dscp_and_v6_prefix_are_projected():
    cases = _cases()
    rate = parse("vyos", cases["vyos-more-icmp-input-rate"]["native"])[ROOT]["vyos-firewall-base"]
    assert rate["base-chain"][0]["base-rule"][0]["limit-rate"] == "10/second"
    state = parse("vyos", cases["vyos-firewall-input"]["native"])[ROOT]["vyos-firewall-base"]
    assert state["base-chain"][0]["base-rule"][0]["state"] == ["established"]
    dscp = parse("vyos", cases["vyos-more-qos-mark-dscp"]["native"])[ROOT]["vyos-firewall-base"]
    assert dscp["base-chain"][0]["base-rule"][0]["set-dscp"] == 46
    v6 = parse("vyos", cases["vyos-phase3-ipv6-base-chain-acl"]["native"])[ROOT][
        "vyos-firewall-base"
    ]
    assert v6["base-chain"][0]["base-rule"][0]["source-prefix"] == "2001:db8:100::/48"


@pytest.mark.parametrize(
    "line",
    [
        "set firewall ipv4 input filter rule 10 source address 2001:db8::/64",
        "set firewall ipv6 input filter rule 10 protocol icmp",
        "set firewall ipv4 input filter rule 10 destination port 22",
        "set firewall ipv4 input filter rule 10 protocol tcp\nset firewall ipv4 input filter rule 10 destination port 0",
        "set firewall ipv4 input filter rule 10 limit rate 0/second",
        "set firewall ipv4 input filter rule 10 limit rate 10/week",
        "set firewall ipv4 input filter rule 10 state established\nset firewall ipv4 input filter rule 10 state established",
        "set firewall ipv4 input filter rule 10 set dscp 46",
        "set firewall ipv4 forward filter rule 10 set dscp ef",
        "set firewall ipv4 forward filter rule 10 set dscp af31",
        "set firewall ipv4 forward filter rule 10 set dscp 64",
        "set firewall ipv4 forward filter rule 0 action accept",
        "set firewall ipv4 forward filter rule 1000000 action accept",
        "set firewall ipv4 forward filter rule 10 action continue",
        "set firewall ipv4 input filter rule 10 mystery value",
        "delete firewall ipv4 input filter rule 10 action",
    ],
)
def test_unsupported_or_invalid_native_settings_reject(line):
    with pytest.raises(ConfigError):
        parse("vyos", "set firewall ipv4 input filter rule 10 action accept\n" + line)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(extra=True),
        lambda d: d["base-chain"][0]["base-rule"][0].update(unknown="lost"),
        lambda d: d["base-chain"][0]["base-rule"][0].update(number=True),
        lambda d: d["base-chain"][0]["base-rule"][0].update(**{"destination-port": 22}),
        lambda d: d["base-chain"][0]["base-rule"][0].update(**{"source-prefix": "2001:db8::/64"}),
        lambda d: d["base-chain"][0]["base-rule"][0].update(**{"limit-rate": "0/second"}),
        lambda d: d["base-chain"][0]["base-rule"][0].update(**{"set-dscp": 64}),
    ],
)
def test_edited_models_reject_unknown_or_unrepresentable_settings(mutate):
    row = {
        "profile": "vyos",
        "base-chain": [
            {
                "family": "ipv4",
                "hook": "input",
                "base-rule": [{"number": 10, "action": "accept", "protocol": "tcp"}],
            }
        ],
    }
    mutate(row)
    with pytest.raises(ConfigError):
        validate(row)


def test_duplicate_native_fields_and_chain_defaults_reject():
    for text in (
        "set firewall ipv4 input filter rule 10 action drop\nset firewall ipv4 input filter rule 10 action accept",
        "set firewall ipv4 input filter default-action drop\nset firewall ipv4 input filter default-action accept",
        "set firewall ipv4 input filter rule 10 action accept\nset firewall ipv4 input filter rule 10 state new\nset firewall ipv4 input filter rule 10 state new",
    ):
        with pytest.raises(ConfigError):
            parse("vyos", text)


def test_review_flags_and_readback_difference_cover_policy_edits():
    source = _cases()["vyos-firewall-input"]["native"]
    candidate = translate("vyos", parse("vyos", source))
    result = check_device("vyos", source, readback=candidate)
    assert result.comparison == "equivalent-model"
    assert "vyos-firewall-input-policy-review-required" in result.candidate.issues
    changed = candidate.replace("default-action drop", "default-action accept")
    mismatch = check_device("vyos", source, readback=changed)
    assert mismatch.comparison == "different"

    rate = _cases()["vyos-more-icmp-input-rate"]["native"]
    rate_result = check_device("vyos", rate, readback=translate("vyos", parse("vyos", rate)))
    assert "vyos-firewall-rate-limit-review-required" in rate_result.candidate.issues
    mark = _cases()["vyos-more-qos-mark-dscp"]["native"]
    mark_result = check_device("vyos", mark, readback=translate("vyos", parse("vyos", mark)))
    assert "vyos-firewall-forwarding-policy-review-required" in mark_result.candidate.issues
    assert "vyos-firewall-dscp-trust-and-marking-review-required" in mark_result.candidate.issues


def test_direct_projection_preserves_optional_default_action_and_canonicalizes_order():
    text = "set firewall ipv4 input filter rule 20 action accept\nset firewall ipv4 input filter rule 10 action drop"
    project = Projection("vyos")
    for stmt in inspect("vyos", text).statements:
        assert project.consume(stmt)
    model = project.data()
    assert model["base-chain"][0].get("default-action") is None
    emitted = render("vyos", model)
    assert emitted.index("rule 10") < emitted.index("rule 20")
    assert parse("vyos", emitted) == parse("vyos", text)


def test_numeric_dscp_round_trips_through_yang_model():
    source = "set firewall ipv4 forward filter rule 10 action accept\nset firewall ipv4 forward filter rule 10 set dscp 46"
    model = parse("vyos", source)
    assert model[ROOT]["vyos-firewall-base"]["base-chain"][0]["base-rule"][0]["set-dscp"] == 46
    assert parse("vyos", translate("vyos", model)) == model


def test_empty_chain_cannot_disappear_from_an_edited_model():
    model = parse("vyos", "set firewall ipv4 input filter default-action drop")
    chain = model[ROOT]["vyos-firewall-base"]["base-chain"][0]
    assert chain["base-rule"] == []
    assert parse("vyos", translate("vyos", model)) == model
    del chain["default-action"]
    with pytest.raises(ConfigError):
        translate("vyos", model)


def test_reused_numbers_remain_distinct_by_family_and_hook():
    text = """set firewall ipv4 input filter rule 10 action accept
set firewall ipv6 input filter rule 10 action reject
set firewall ipv4 forward filter rule 10 action drop
set firewall ipv4 input filter rule 10 protocol tcp
set firewall ipv6 input filter rule 10 protocol icmpv6
set firewall ipv4 forward filter rule 10 protocol udp
"""
    model = parse("vyos", text)
    assert parse("vyos", translate("vyos", model)) == model
    assert {
        (row["family"], row["hook"]): row["base-rule"][0]["protocol"]
        for row in model[ROOT]["vyos-firewall-base"]["base-chain"]
    } == {("ipv4", "input"): "tcp", ("ipv6", "input"): "icmpv6", ("ipv4", "forward"): "udp"}
