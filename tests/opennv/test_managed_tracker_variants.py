"""Qualified IOS XE SD-WAN endpoint tracker forms and strict model checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references
from tools.tracker_vectors import vectors

EDGE = "iosxe_sdwan"
FIXTURE = Path(__file__).parents[2] / "fixtures/hardware/iosxe_sdwan.json"


def test_hardware_tracker_examples_reject_interval_10_but_round_trip_at_20():
    examples = {
        row["id"]: row
        for row in json.loads(FIXTURE.read_text())
        if row["id"] in {"iosxe-sdwan-tracking-ip", "iosxe-sdwan-tracking-tcp"}
    }
    assert set(examples) == {"iosxe-sdwan-tracking-ip", "iosxe-sdwan-tracking-tcp"}
    for case_id, example in examples.items():
        native = example["native"]
        assert native.count("interval 10") == 1, case_id
        with pytest.raises(ConfigError, match="Invalid opennv-rosetta YANG data"):
            parse(EDGE, native)

        corrected = native.replace("interval 10", "interval 20", 1)
        candidate = parse(EDGE, corrected)
        assert candidate[ROOT]["sd-wan"]["endpoint-tracker"][0]["interval"] == 20
        assert parse(EDGE, translate(EDGE, candidate)) == candidate


def test_static_route_endpoint_variants_round_trip_with_explicit_track_objects():
    cases = list(vectors(EDGE, lambda identifier, native, **model: (identifier, native, model)))
    assert [row[0] for row in cases] == [
        "metrack-endpoint-ip",
        "metrack-endpoint-tcp-443",
        "metrack-endpoint-tcp-10001",
        "metrack-endpoint-udp-53",
        "metrack-route-tcp-vpn-101",
    ]
    for identifier, native, expected in cases:
        candidate = parse(EDGE, native)
        assert candidate == {ROOT: expected}, identifier
        tracker = candidate[ROOT]["sd-wan"]["endpoint-tracker"][0]
        assert tracker["tracked"] is True
        assert parse(EDGE, translate(EDGE, candidate)) == candidate, identifier
        if "vrf-static-route" in candidate[ROOT].get("routing", {}):
            assert not check_references(candidate, implicit_vrfs=("101",)), identifier
            assert (
                "ip route vrf 101 198.51.100.0 255.255.255.0 192.0.2.1 10 track name ROUTE-TCP"
                in translate(EDGE, candidate)
            )


def test_tracker_option_boundaries_are_inclusive_and_invalid_values_reject():
    for interval in (20, 600):
        text = (
            "endpoint-tracker BOUND\n tracker-type static-route\n"
            f" endpoint-ip 192.0.2.1\n interval {interval}\n"
        )
        candidate = parse(EDGE, text)
        assert parse(EDGE, translate(EDGE, candidate)) == candidate
    for interval in (19, 601):
        text = (
            "endpoint-tracker BOUND\n tracker-type static-route\n"
            f" endpoint-ip 192.0.2.1\n interval {interval}\n"
        )
        with pytest.raises(ConfigError):
            parse(EDGE, text)


def test_tracker_variant_model_mutations_fail_validation():
    source = (
        "endpoint-tracker WEB\n tracker-type static-route\n"
        " endpoint-ip 192.0.2.80 tcp 443\n threshold 250\n interval 30\n multiplier 2\n"
        "track WEB endpoint-tracker\n"
    )
    original = parse(EDGE, source)
    mutations = (
        ("protocol", "sctp"),
        ("port", 0),
        ("port", 65536),
        ("endpoint-ip", "2001:db8::80"),
        ("tracked", False),
        ("surprise", True),
    )
    for key, value in mutations:
        candidate = json.loads(json.dumps(original))
        row = candidate[ROOT]["sd-wan"]["endpoint-tracker"][0]
        row[key] = value
        with pytest.raises(ConfigError):
            translate(EDGE, candidate)


def test_endpoint_protocol_and_port_are_an_atomic_pair():
    candidate = parse(
        EDGE,
        "endpoint-tracker WEB\n tracker-type static-route\n endpoint-ip 192.0.2.80 tcp 443\n",
    )
    row = candidate[ROOT]["sd-wan"]["endpoint-tracker"][0]
    del row["port"]
    with pytest.raises(ConfigError):
        translate(EDGE, candidate)
    row["port"] = 443
    del row["protocol"]
    with pytest.raises(ConfigError):
        translate(EDGE, candidate)


@pytest.mark.parametrize(
    "text",
    [
        "endpoint-tracker T\n tracker-type static-route\n endpoint-ip 192.0.2.1 tcp 0\n",
        "endpoint-tracker T\n tracker-type static-route\n endpoint-ip 192.0.2.1 tcp 65536\n",
        "endpoint-tracker T\n tracker-type static-route\n endpoint-ip 192.0.2.1 sctp 443\n",
        "endpoint-tracker T\n tracker-type static-route\n endpoint-ip 2001:db8::1 tcp 443\n",
        "endpoint-tracker T\n tracker-type static-route\n endpoint-ip 192.0.2.1\n endpoint-ip 192.0.2.2 tcp 443\n",
        "endpoint-tracker T\n tracker-type static-route\n endpoint-ip 192.0.2.1 tcp 443\n tcp 443\n",
    ],
)
def test_malformed_or_duplicate_endpoint_forms_are_rejected(text):
    with pytest.raises(ConfigError):
        parse(EDGE, text)


def test_tracked_route_reference_requires_defined_tracker_and_track_object():
    source = (
        "endpoint-tracker ROUTE-TCP\n tracker-type static-route\n"
        " endpoint-ip 192.0.2.66 tcp 443\n interval 20\n"
        "ip route vrf 101 198.51.100.0 255.255.255.0 192.0.2.1 10 track name ROUTE-TCP\n"
    )
    result = check_device(EDGE, source, implicit_vrfs=("101",))
    assert result.candidate.round_trip
    assert {issue.code for issue in result.candidate.unresolved} == {
        "static-route-endpoint-tracker"
    }

    bound = source.replace(
        " endpoint-ip 192.0.2.66 tcp 443\n interval 20\n",
        " endpoint-ip 192.0.2.66 tcp 443\n interval 20\ntrack ROUTE-TCP endpoint-tracker\n",
    )
    checked = check_device(EDGE, bound, implicit_vrfs=("101",))
    assert checked.candidate.round_trip
    assert not checked.candidate.unresolved


def test_tracked_route_cannot_translate_to_another_profile():
    candidate = parse(
        EDGE,
        "endpoint-tracker ROUTE-TCP\n tracker-type static-route\n"
        " endpoint-ip 192.0.2.66 tcp 443\n interval 20\n"
        "track ROUTE-TCP endpoint-tracker\n"
        "ip route vrf 101 198.51.100.0 255.255.255.0 192.0.2.1 10 track name ROUTE-TCP\n",
    )
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


@pytest.mark.parametrize(
    "native",
    [
        "ip route vrf 101 198.51.100.0 255.255.255.0 192.0.2.1 track name EDGE",
        "ip route vrf 101 198.51.100.0 255.255.255.0 192.0.2.1 0 track name EDGE",
        "ip route vrf 101 198.51.100.0 255.255.255.0 192.0.2.1 256 track name EDGE",
        "ip route vrf 512 198.51.100.0 255.255.255.0 192.0.2.1 10 track name EDGE",
        "ip route vrf 101 2001:db8:1::/64 2001:db8::1 10 track name EDGE",
        "ip route vrf 101 198.51.100.0/24 192.0.2.1 10 track name EDGE",
    ],
)
def test_unqualified_or_invalid_managed_tracked_route_syntax_rejects(native):
    with pytest.raises(ConfigError):
        parse(EDGE, native)


def test_endpoint_tracker_cannot_be_reused_across_service_vpns():
    source = (
        "endpoint-tracker SHARED\n tracker-type static-route\n"
        " endpoint-ip 192.0.2.99\n interval 20\ntrack SHARED endpoint-tracker\n"
        "ip route vrf 101 198.51.100.0 255.255.255.0 192.0.2.1 10 track name SHARED\n"
        "ip route vrf 102 203.0.113.0 255.255.255.0 192.0.2.2 10 track name SHARED\n"
    )
    checked = check_device(EDGE, source, implicit_vrfs=("101", "102"))
    assert checked.candidate.round_trip
    assert [(issue.code, issue.item) for issue in checked.candidate.unresolved] == [
        ("static-route-tracker-cross-vrf", 2)
    ]

    same_vpn = source.replace("vrf 102 203.0.113.0", "vrf 101 203.0.113.0")
    checked_same_vpn = check_device(EDGE, same_vpn, implicit_vrfs=("101",))
    assert checked_same_vpn.candidate.round_trip
    assert not checked_same_vpn.candidate.unresolved
