"""Focused QoS projection tests; forwarding behavior remains hardware-specific."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.qos import Projection, render, validate


def project(platform: str, text: str):
    result = Projection(platform)
    unconsumed = []
    for statement in inspect(platform, text).statements:
        if not result.consume(statement):
            if not (
                statement.command == "control-plane"
                or statement.command.startswith("interface ")
                or statement.command.startswith("access-list ")
            ):
                unconsumed.append(statement.command)
    return result, unconsumed


CASES = {
    "ios": """class-map match-all LAB-CONTROL
 match access-group 101
policy-map LAB-COPP
 class LAB-CONTROL
  police 10000 conform-action transmit exceed-action drop
control-plane
 service-policy input LAB-COPP
""",
    "iosxe": """class-map match-any LAB-VOICE
 match dscp ef
 match cos 5
policy-map LAB-MARK
 class LAB-VOICE
  set dscp ef
interface GigabitEthernet0/0/0
 service-policy input LAB-MARK
""",
    "iosxe_sdwan": """class-map match-any LAB-VOICE
 match dscp ef
policy-map LAB-SERVICE-QOS
 class LAB-VOICE
  priority percent 20
interface GigabitEthernet3
 service-policy output LAB-SERVICE-QOS
""",
    "eos": """class-map type qos LAB-CLASS
  match ip access-group LAB-QOS-ACL
policy-map type quality-of-service LAB-POLICY
  class LAB-CLASS
    set dscp 18
interface Ethernet1
  qos trust dscp
  shape rate 5000000
""",
    "nxos": """class-map type qos match-any LAB-VOICE
  match dscp ef
policy-map type qos LAB-MARK
  class type qos LAB-VOICE
    set qos-group 5
interface Ethernet1/1
  service-policy type qos input LAB-MARK
""",
    "iosxr": """class-map match-any LAB-VOICE
 match dscp ef
end-class-map
policy-map LAB-SHAPE
 class class-default
  shape average percent 40
 end-class
end-policy-map
interface TenGigE0/0/0/7
 service-policy output LAB-SHAPE
""",
}

RESEARCH_CASES = (
    [("ios", case) for case in ("ios-qos-class", "ios-qos-mark", "ios-qos-police", "ios-qos-shape")]
    + [
        ("iosxe", case)
        for case in (
            "iosxe-qos-class-map",
            "iosxe-qos-classification",
            "iosxe-qos-marking",
            "iosxe-qos-policing",
            "iosxe-qos-shaping",
        )
    ]
    + [("iosxe_sdwan", "iosxe-sdwan-service-qos")]
    + [
        ("ios", case)
        for case in ("ios-qos-wred-default", "ios-qos-wred-dscp", "ios-qos-wred-precedence")
    ]
    + [
        ("iosxe", case)
        for case in (
            "iosxe-qos-wred-dscp-mode",
            "iosxe-qos-wred-af11-threshold",
            "iosxe-qos-wred-ef-threshold",
            "iosxe-qos-dscp-queue-limit",
        )
    ]
    + [
        ("iosxe_sdwan", case)
        for case in (
            "iosxe-sdwan-qos-wred-default",
            "iosxe-sdwan-qos-wred-class-default",
            "iosxe-sdwan-qos-wred-precedence",
        )
    ]
    + [
        ("eos", case)
        for case in (
            "eos-qos-trust-dscp",
            "eos-qos-classification",
            "eos-qos-trust",
            "eos-qos-police",
            "eos-qos-port-shaping",
        )
    ]
    + [
        ("nxos", case)
        for case in (
            "nxos-qos-classification",
            "nxos-qos-marking",
            "nxos-qos-policing",
            "nxos-qos-shaping-scheduling",
        )
    ]
    + [
        ("iosxr", case)
        for case in (
            "iosxr-qos-egress-shape-policy-map",
            "iosxr-qos-marking-class-policy",
            "iosxr-qos-police-policy",
        )
    ]
)


@pytest.mark.parametrize("platform", CASES)
def test_profile_examples_have_typed_round_trip(platform):
    projection, unconsumed = project(platform, CASES[platform])
    data = projection.data()
    assert data is not None
    assert not unconsumed
    validate(data)
    rendered = render(platform, data)
    reparsed, extra = project(platform, rendered)
    assert not extra
    assert reparsed.data() == data


@pytest.mark.parametrize("platform", CASES)
def test_public_parser_and_translator_include_qos_after_integration(platform):
    from opennv_rosetta import parse, translate

    model = parse(platform, CASES[platform])
    translated = translate(platform, model)
    restored = parse(platform, translated)
    assert restored == model
    assert "qos" in model["opennv-rosetta:device"]


@pytest.mark.parametrize(("platform", "case_id"), RESEARCH_CASES)
def test_supported_research_examples_parse_and_translate(platform, case_id):
    path = Path(__file__).parents[2] / "fixtures" / "research" / f"{platform}.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    native = next(row["native"] for row in rows if row["id"] == case_id)
    from opennv_rosetta import parse, translate

    model = parse(platform, native)
    assert parse(platform, translate(platform, model)) == model


def test_ios_policer_preserves_both_burst_values_and_actions():
    projection, _ = project(
        "ios",
        """class-map LAB-BULK
 match access-group 102
policy-map LAB-POLICE
 class LAB-BULK
  police 800000 1500 4000 conform-action transmit exceed-action drop
""",
    )
    action = projection.data()["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0]
    assert action == {
        "kind": "police",
        "rate": "800000",
        "unit": "bps",
        "burst": 1500,
        "burst-unit": "bytes",
        "excess-burst": 4000,
        "excess-burst-unit": "bytes",
        "conform": "transmit",
        "exceed": "drop",
    }


def test_nxos_queue_policy_keeps_min_and_max_shape_distinct():
    projection, _ = project(
        "nxos",
        """policy-map type queuing LAB-EGRESS
  class type queuing c-out-8q-q3
    bandwidth percent 20
    shape min 100 mbps max 500 mbps
""",
    )
    actions = projection.data()["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"]
    assert actions == [
        {"kind": "bandwidth-percent", "value": "20"},
        {
            "kind": "shape-range",
            "rate": "100",
            "unit": "mbps",
            "maximum-rate": "500",
            "maximum-unit": "mbps",
        },
    ]


def test_xr_police_subcommands_attach_to_the_preceding_rate():
    projection, _ = project(
        "iosxr",
        """policy-map LAB-POLICE
 class class-default
  police rate 100 mbps
   conform-action transmit
   exceed-action drop
  end-class
end-policy-map
""",
    )
    action = projection.data()["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0]
    assert action == {
        "kind": "police",
        "rate": "100",
        "unit": "mbps",
        "conform": "transmit",
        "exceed": "drop",
    }


@pytest.mark.parametrize(
    "platform,text",
    [
        ("ios", "policy-map P\n class class-default\n  shape min 1 mbps max 2 mbps\n"),
        ("nxos", "policy-map type qos P\n  class type qos C\n    priority percent 20\n"),
        (
            "eos",
            "policy-map type quality-of-service P\n  class class-default\n    police rate 100 mbps\n",
        ),
        (
            "iosxr",
            "policy-map P\n class class-default\n  police rate 100 mbps\n   conform-action transmit\n",
        ),
        ("iosxe_sdwan", "policy-map P\n class C\n  set cos 9\n"),
        ("iosxe", "class-map match-any C\n match dscp 64\n"),
    ],
)
def test_unsupported_or_incomplete_qos_inputs_fail_closed(platform, text):
    with pytest.raises(ConfigError):
        projection, _ = project(platform, text)
        validate(projection.data())


def test_typed_profile_cannot_be_rendered_as_another_platform():
    projection, _ = project("eos", "interface Ethernet1\n  qos trust dscp\n")
    with pytest.raises(ConfigError):
        render("ios", projection.data())


def test_duplicate_binding_and_duplicate_action_are_rejected():
    projection, _ = project(
        "iosxe",
        "policy-map P\n class class-default\n  set dscp ef\ninterface GigabitEthernet0/0/0\n service-policy input P\n",
    )
    data = projection.data()
    data["qos-service-policy-binding"].append(dict(data["qos-service-policy-binding"][0]))
    with pytest.raises(ConfigError):
        validate(data)
    projection, _ = project("iosxe", "policy-map P\n class class-default\n  set dscp ef\n")
    data = projection.data()
    data["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"].append(
        dict(data["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0])
    )
    with pytest.raises(ConfigError):
        validate(data)


def test_presence_requires_profile_and_nonempty_typed_tables():
    empty = {
        "profile": "ios",
        "qos-class-map": [],
        "qos-policy-map": [],
        "qos-service-policy-binding": [],
        "qos-interface-setting": [],
    }
    with pytest.raises(ConfigError):
        validate(empty)
    with pytest.raises(ConfigError):
        validate({**empty, "profile": None})


def test_empty_control_plane_and_stray_xr_terminators_are_not_ignored():
    ios = Projection("ios")
    statement = inspect("ios", "control-plane\n").statements[0]
    assert ios.consume(statement)
    with pytest.raises(ConfigError, match="Empty control-plane"):
        ios.data()

    xr = Projection("iosxr")
    stray = inspect("iosxr", "end-policy-map\n").statements[0]
    assert not xr.consume(stray)


def test_control_plane_qos_is_input_only():
    from opennv_rosetta import parse

    text = """policy-map CP
 class class-default
  police 10000 conform-action transmit exceed-action drop
control-plane
 service-policy output CP
"""
    with pytest.raises(ConfigError, match="Unsupported control-plane"):
        parse("ios", text)


def test_competing_same_direction_bindings_are_rejected_but_opposite_directions_are_valid():
    competing = """policy-map IN-A
 class class-default
  set dscp ef
policy-map IN-B
 class class-default
  set dscp cs1
interface Ethernet1
 service-policy input IN-A
 service-policy input IN-B
"""
    with pytest.raises(ConfigError, match="Conflicting QoS policies"):
        from opennv_rosetta import parse

        parse("iosxe", competing)

    opposite = competing.replace("service-policy input IN-B", "service-policy output IN-B")
    from opennv_rosetta import parse, translate

    model = parse("iosxe", opposite)
    assert parse("iosxe", translate("iosxe", model)) == model


def test_shape_units_are_compared_after_conversion_and_renderer_rejects_inversion():
    equivalent = """policy-map type queuing LAB-EGRESS
 class type queuing c-out-8q-q3
  shape min 1000 mbps max 1 gbps
"""
    projection, _ = project("nxos", equivalent)
    validate(projection.data())

    inverted = equivalent.replace("1000 mbps max 1 gbps", "1001 mbps max 1 gbps")
    with pytest.raises(ConfigError, match="minimum shape rate"):
        project("nxos", inverted)


@pytest.mark.parametrize(
    "platform,action",
    [
        (
            "eos",
            {"kind": "police", "rate": "10", "unit": "bps", "burst": 1, "burst-unit": "bytes"},
        ),
        (
            "nxos",
            {
                "kind": "police",
                "rate": "10",
                "unit": "mbps",
                "burst": 1,
                "burst-unit": "bytes",
                "conform": "drop",
                "violate": "drop",
            },
        ),
        (
            "iosxr",
            {
                "kind": "police",
                "rate": "10",
                "unit": "mbps",
                "burst": 100,
                "burst-unit": "bytes",
                "conform": "transmit",
                "exceed": "drop",
            },
        ),
        ("ios", {"kind": "bandwidth-percent", "value": "50"}),
    ],
)
def test_unrepresentable_direct_action_values_are_rejected(platform, action):
    base = {
        "ios": "policy-map P\n class class-default\n  set dscp ef\n",
        "iosxe": "policy-map P\n class class-default\n  set dscp ef\n",
        "iosxe_sdwan": "policy-map P\n class class-default\n  set dscp ef\n",
        "eos": "policy-map type quality-of-service P\n class class-default\n  set dscp ef\n",
        "nxos": "policy-map type qos P\n class type qos class-default\n  set qos-group 1\n",
        "iosxr": "policy-map P\n class class-default\n  set dscp ef\n",
    }[platform]
    projection, _ = project(platform, base)
    data = projection.data()
    data["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"] = [action]
    with pytest.raises(ConfigError):
        render(platform, data)


def test_nested_policy_scope_is_not_consumed_as_an_attachment():
    from opennv_rosetta import parse

    text = """policy-map OUTER
 class class-default
  service-policy input INNER
"""
    with pytest.raises(ConfigError):
        parse("iosxe", text)


def test_duplicate_named_and_numeric_dscp_match_is_rejected():
    text = "class-map match-any C\n match dscp ef\n match dscp 46\n"
    with pytest.raises(ConfigError, match="Duplicate QoS class match"):
        project("ios", text)


@pytest.mark.parametrize("platform", ["ios", "iosxe", "iosxe_sdwan"])
def test_hardware_wred_fixtures_round_trip(platform):
    root = Path(__file__).parents[2] / "fixtures" / "hardware" / f"{platform}.json"
    rows = json.loads(root.read_text())
    cases = [row for row in rows if row["feature"] == "Buffers and WRED"]
    assert cases
    for case in cases:
        projection, unconsumed = project(platform, case["native"])
        assert not unconsumed, (case["id"], unconsumed)
        data = projection.data()
        assert data is not None, case["id"]
        validate(data)
        rendered = render(platform, data)
        again, remaining = project(platform, rendered)
        assert not remaining, (case["id"], remaining)
        assert again.data() == data


@pytest.mark.parametrize(
    "native",
    [
        "policy-map P\n class class-default\n  random-detect dscp af11 percent 20 10\n",
        "policy-map P\n class class-default\n  random-detect dscp-based\n  random-detect dscp 64 percent 10 20\n",
        "policy-map P\n class class-default\n  random-detect dscp af11 percent 10 20\n",
        "policy-map P\n class class-default\n  queue-limit dscp 2 percent 0\n",
    ],
)
def test_invalid_wred_thresholds_are_rejected(native):
    with pytest.raises(ConfigError):
        projection, unconsumed = project("iosxe", native)
        assert not unconsumed
        validate(projection.data())


def test_managed_wred_rejects_thresholds_and_unqualified_dscp_mode():
    from opennv_rosetta import parse

    for command in (
        "random-detect dscp-based",
        "queue-limit dscp 5 percent 70",
        "random-detect dscp af11 percent 10 30",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", f"policy-map LAB\n class class-default\n  {command}\n")
