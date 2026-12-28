"""IOS XR segment-routing typed projection coverage."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate, validate
from opennv_rosetta.native import inspect
from opennv_rosetta.xr_segment import Projection, render


def project(text):
    result = Projection("iosxr")
    rest = [s.command for s in inspect("iosxr", text).statements if not result.consume(s)]
    return result.data(), rest


def test_research_examples_are_typed_and_round_trip():
    wanted = {
        "iosxr-sr-global-block-default",
        "iosxr-sr-global-block-high-range",
        "iosxr-sr-isis-ipv4",
        "iosxr-sr-isis-ipv6",
        "iosxr-sr-isis-dual-stack",
        "iosxr-srv6-locator-core",
        "iosxr-srv6-locator-edge",
        "iosxr-srte-explicit-two-segment",
        "iosxr-srte-explicit-v6-endpoint",
        "iosxr-srte-dynamic-primary",
        "iosxr-srte-dynamic-backup-policy",
        "iosxr-srte-ipv6-endpoint-mpls-explicit",
        "iosxr-srte-binding-sid-explicit-path",
        "iosxr-srte-binding-sid-dynamic-pcep",
        "iosxr-srte-binding-sid-stitch-label",
    }
    cases = [
        r
        for r in json.loads(
            (Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text()
        )
        if r["id"] in wanted
    ]
    assert {row["id"] for row in cases} == wanted
    for case in cases:
        data, remaining = project(case["native"])
        assert data is not None, case["id"]
        if not remaining:
            assert render("iosxr", data) == case["native"]
        device = parse("iosxr", case["native"])
        output = translate("iosxr", device)
        assert parse("iosxr", output) == device


def test_isis_sr_mpls_is_consumed_but_other_isis_is_preserved():
    data, remaining = project(
        "router isis CORE\n address-family ipv4 unicast\n  segment-routing mpls\n"
    )
    assert data["isis"] == [{"instance": "CORE", "family": "ipv4", "sr-mpls": True}]
    assert remaining == ["router isis CORE", "address-family ipv4 unicast"]


@pytest.mark.parametrize(
    "native",
    [
        "segment-routing global-block 23999 16000\n",
        "segment-routing global-block 16000 16000\n",
        "segment-routing srv6\n locators\n  locator CORE\n   prefix 2001:db8::1/48\n",
        "segment-routing srv6\n locators\n  locator CORE\n   prefix 192.0.2.0/24\n",
        "segment-routing\n traffic-eng\n  policy P\n   color 1 end-point ipv4 192.0.2.1\n   candidate-paths\n    preference 100\n     explicit segment-list MISSING\n",
        "segment-routing\n traffic-eng\n  segment-list SL\n   index 10 mpls label 16001\n   index 10 mpls label 16002\n",
        "segment-routing\n traffic-eng\n  policy P\n   color 1 end-point ipv4 192.0.2.1\n   candidate-paths\n    preference 100\n     dynamic\n   candidate-paths\n    preference 200\n     dynamic\n",
        "segment-routing\n traffic-eng\n  policy P\n   color 1 end-point ipv4 192.0.2.1\n   candidate-paths\n    preference 100\n     dynamic\n      metric igp\n",
    ],
)
def test_invalid_or_unsupported_commands_reject(native):
    with pytest.raises(ConfigError):
        project(native)


def test_duplicate_global_block_rejects():
    with pytest.raises(ConfigError):
        project(
            "segment-routing global-block 16000 23999\nsegment-routing global-block 20000 23999\n"
        )


def test_last_legal_mpls_label_and_srgb_boundary_round_trip():
    native = (
        "segment-routing global-block 1048574 1048575\n"
        "segment-routing\n traffic-eng\n  segment-list TOP_LABEL\n"
        "   index 1 mpls label 1048575\n"
    )
    data, remaining = project(native)
    assert not remaining
    assert render("iosxr", data) == native


def test_duplicate_policy_color_endpoint_rejects():
    with pytest.raises(ConfigError, match="color and endpoint"):
        project(
            "segment-routing\n traffic-eng\n"
            "  policy P1\n   color 99 end-point ipv4 192.0.2.1\n"
            "   candidate-paths\n    preference 100\n     dynamic\n"
            "  policy P2\n   color 99 end-point ipv4 192.0.2.1\n"
            "   candidate-paths\n    preference 100\n     dynamic\n"
        )


def test_sr_mpls_activation_requires_typed_isis_process_and_family():
    candidate = parse(
        "iosxr",
        "router isis CORE\n net 49.0001.0000.0000.0001.00\n"
        " address-family ipv4 unicast\n"
        "segment-routing\n traffic-eng\n",
    )
    # A traffic-eng-only parse has no SR-MPLS activation; add a valid typed
    # activation and then verify profile validation catches a dangling ref.
    data = {
        "profile": "iosxr",
        "isis": [{"instance": "CORE", "family": "ipv4", "sr-mpls": True}],
        "srgb": [],
        "locator": [],
        "segment-list": [],
        "policy": [],
    }
    candidate["opennv-rosetta:device"]["xr-segment"] = data
    candidate["opennv-rosetta:device"]["routing"]["isis-process"] = []
    with pytest.raises(ConfigError, match="matching typed IOS XR IS-IS"):
        validate(candidate)


def test_research_binding_sid_example_is_typed_and_round_trips():
    rows = json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text())
    case = next(row for row in rows if row["id"] == "iosxr-sr-policy-binding-sid")
    data, remaining = project(case["native"])
    assert not remaining
    assert data["policy"][0]["binding-sid"] == 16003
    output = render("iosxr", data)
    assert parse("iosxr", output) == parse("iosxr", case["native"])


def test_binding_sid_explicit_and_dynamic_proposals_round_trip():
    wanted = {
        "iosxr-sr-global-block-default",
        "iosxr-sr-global-block-high-range",
        "iosxr-sr-isis-ipv4",
        "iosxr-sr-isis-ipv6",
        "iosxr-sr-isis-dual-stack",
        "iosxr-srv6-locator-core",
        "iosxr-srv6-locator-edge",
        "iosxr-srte-explicit-two-segment",
        "iosxr-srte-explicit-v6-endpoint",
        "iosxr-srte-dynamic-primary",
        "iosxr-srte-dynamic-backup-policy",
        "iosxr-srte-ipv6-endpoint-mpls-explicit",
        "iosxr-srte-binding-sid-explicit-path",
        "iosxr-srte-binding-sid-dynamic-pcep",
        "iosxr-srte-binding-sid-stitch-label",
    }
    cases = [
        r
        for r in json.loads(
            (Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text()
        )
        if r["id"] in wanted
    ]
    assert {row["id"] for row in cases} == wanted
    selected = [row for row in cases if row["id"].startswith("iosxr-srte-binding-sid-")]
    assert len(selected) >= 3
    for case in selected:
        data, remaining = project(case["native"])
        assert not remaining
        assert data["policy"][0]["binding-sid"] >= 16
        assert render("iosxr", data) == case["native"]


@pytest.mark.parametrize(
    "native",
    [
        "segment-routing\n traffic-eng\n  policy P\n   binding-sid mpls 15\n   color 1 end-point ipv4 192.0.2.1\n   candidate-paths\n    preference 100\n     dynamic\n",
        "segment-routing\n traffic-eng\n  policy P\n   binding-sid mpls 1048576\n   color 1 end-point ipv4 192.0.2.1\n   candidate-paths\n    preference 100\n     dynamic\n",
        "segment-routing\n traffic-eng\n  policy P\n   binding-sid mpls 16001\n   binding-sid mpls 16002\n   color 1 end-point ipv4 192.0.2.1\n   candidate-paths\n    preference 100\n     dynamic\n",
        "segment-routing\n traffic-eng\n  policy P1\n   binding-sid mpls 16001\n   color 1 end-point ipv4 192.0.2.1\n   candidate-paths\n    preference 100\n     dynamic\n  policy P2\n   binding-sid mpls 16001\n   color 2 end-point ipv4 192.0.2.2\n   candidate-paths\n    preference 100\n     dynamic\n",
        "segment-routing\n traffic-eng\n  policy P\n   binding-sid mpls 16001\n",
    ],
)
def test_invalid_binding_sid_and_partial_policy_reject(native):
    with pytest.raises(ConfigError):
        project(native)


def test_typed_binding_sid_duplicate_rejected():
    data = {
        "profile": "iosxr",
        "isis": [],
        "srgb": [],
        "locator": [],
        "segment-list": [],
        "policy": [
            {
                "name": "P1",
                "color": 1,
                "endpoint": "192.0.2.1",
                "path-kind": "dynamic",
                "preference": 100,
                "binding-sid": 16001,
            },
            {
                "name": "P2",
                "color": 2,
                "endpoint": "192.0.2.2",
                "path-kind": "dynamic",
                "preference": 100,
                "binding-sid": 16001,
            },
        ],
    }
    candidate = {"opennv-rosetta:device": {"xr-segment": data}}
    with pytest.raises(ConfigError):
        validate(candidate)


def test_xr_segment_always_requires_device_review():
    text = "segment-routing global-block 16000 23999\n"
    assert (
        "iosxr-segment-routing-label-and-forwarding-review-required"
        in check_device("iosxr", text).candidate.issues
    )


def test_unsupported_rsvp_and_pcep_configuration_is_not_passed_through():
    with pytest.raises(ConfigError):
        project("segment-routing\n traffic-eng\n  pce\n   address ipv4 192.0.2.50\n")
