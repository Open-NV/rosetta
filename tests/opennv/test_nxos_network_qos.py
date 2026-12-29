"""NX-OS network-QoS policy projection and conservative PFC checks."""

import json

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

POLICY = """class-map type network-qos match-any NQ-LOSSLESS
 match qos-group 3
policy-map type network-qos NQ-POLICY
 class type network-qos NQ-LOSSLESS
  pause pfc-cos 3 receive
  mtu 9216
system qos
 service-policy type network-qos NQ-POLICY
"""


def test_network_qos_pfc_mtu_and_system_binding_round_trip():
    model = parse("nxos", POLICY)
    qos = model[ROOT]["qos"]
    assert qos["qos-class-map"] == [
        {
            "name": "NQ-LOSSLESS",
            "map-type": "network-qos",
            "match-mode": "match-any",
            "qos-match": [{"kind": "qos-group", "value": "3"}],
        }
    ]
    assert qos["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"] == [
        {"kind": "pause-pfc-cos", "nx-pfc-cos": 3, "receive-only": True},
        {"kind": "network-mtu", "nx-mtu": 9216},
    ]
    assert qos["qos-service-policy-binding"] == [
        {
            "target-kind": "system-qos",
            "target": "system-qos",
            "direction": "system",
            "policy-type": "network-qos",
            "policy-name": "NQ-POLICY",
        }
    ]
    assert parse("nxos", translate("nxos", model)) == model

    result = check_device("nxos", POLICY, readback=translate("nxos", model))
    assert result.candidate.round_trip
    assert not result.candidate.unresolved
    assert result.comparison == "equivalent-model"
    assert {
        "nxos-network-qos-buffer-and-pause-review-required",
        "nxos-system-qos-disruption-review-required",
    } <= set(result.candidate.issues)


@pytest.mark.parametrize("cos", range(8))
@pytest.mark.parametrize("receive", ["", " receive"])
def test_each_single_pfc_cos_and_optional_receive_are_typed(cos, receive):
    text = POLICY.replace("pause pfc-cos 3 receive", f"pause pfc-cos {cos}{receive}")
    model = parse("nxos", text)
    action = model[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0]
    expected = {"kind": "pause-pfc-cos", "nx-pfc-cos": cos}
    if receive:
        expected["receive-only"] = True
    assert action == expected
    assert parse("nxos", translate("nxos", model)) == model


@pytest.mark.parametrize("mtu", [1500, 9216])
def test_network_mtu_inclusive_boundaries(mtu):
    model = parse("nxos", POLICY.replace("mtu 9216", f"mtu {mtu}"))
    action = model[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][1]
    assert action == {"kind": "network-mtu", "nx-mtu": mtu}
    assert parse("nxos", translate("nxos", model)) == model


@pytest.mark.parametrize("group", range(4))
def test_network_qos_user_class_qos_group_range_is_zero_through_three(group):
    text = POLICY.replace("match qos-group 3", f"match qos-group {group}")
    model = parse("nxos", text)
    assert model[ROOT]["qos"]["qos-class-map"][0]["qos-match"][0]["value"] == str(group)
    assert parse("nxos", translate("nxos", model)) == model


@pytest.mark.parametrize("group", range(4, 8))
def test_network_qos_user_class_rejects_groups_above_three(group):
    with pytest.raises(ConfigError):
        parse("nxos", POLICY.replace("match qos-group 3", f"match qos-group {group}"))


@pytest.mark.parametrize(
    "text",
    [
        POLICY.replace("pause pfc-cos 3 receive", "pause pfc-cos 8"),
        POLICY.replace("pause pfc-cos 3 receive", "pause pfc-cos 3,4"),
        POLICY.replace("pause pfc-cos 3 receive", "pause pfc-cos 3 tx"),
        POLICY.replace("mtu 9216", "mtu 1499"),
        POLICY.replace("mtu 9216", "mtu 9217"),
        POLICY.replace("mtu 9216", "mtu 1500.0"),
        POLICY.replace(
            "class-map type network-qos match-any", "class-map type network-qos match-all"
        ),
    ],
)
def test_rejects_unsupported_pfc_mtu_and_network_match_forms(text):
    with pytest.raises(ConfigError):
        parse("nxos", text)


def test_network_qos_actions_are_directly_scoped_and_duplicates_are_rejected():
    nested = POLICY.replace(
        "  mtu 9216",
        "  class type network-qos NQ-LOSSLESS\n   mtu 9216",
    )
    duplicate_pfc = POLICY.replace("  mtu 9216", "  pause pfc-cos 3\n  mtu 9216")
    duplicate_mtu = POLICY.replace("  mtu 9216", "  mtu 1500\n  mtu 9216")
    duplicate_binding = POLICY + "system qos\n service-policy type network-qos NQ-POLICY\n"
    for text in (nested, duplicate_pfc, duplicate_mtu, duplicate_binding):
        with pytest.raises(ConfigError):
            parse("nxos", text)


def test_system_qos_binding_requires_a_declared_network_qos_policy():
    for text in (
        POLICY.replace(
            "service-policy type network-qos NQ-POLICY", "service-policy type network-qos MISSING"
        ),
        POLICY.replace("class type network-qos NQ-LOSSLESS", "class type network-qos MISSING"),
    ):
        report = check_device("nxos", text)
        assert not report.candidate.passed
        assert report.candidate.unresolved


def test_policy_body_without_its_header_is_malformed_not_an_unresolved_reference():
    text = POLICY.replace("policy-map type network-qos NQ-POLICY\n", "")
    report = check_device("nxos", text)
    assert not report.candidate.passed
    assert "invalid-or-unsupported-configuration" in report.candidate.issues
    assert not report.candidate.unresolved


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("nx-mtu",), True),
        (("nx-mtu",), "9216"),
        (("nx-pfc-cos",), 8),
        (("receive-only",), False),
    ],
)
def test_validate_rejects_typed_data_mutation(path, value):
    model = parse("nxos", POLICY)
    data = json.loads(json.dumps(model))
    action = data[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0]
    if path[0] == "nx-mtu":
        action = data[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][1]
    action[path[0]] = value
    with pytest.raises(ConfigError):
        validate(data)


def test_eight_queue_system_network_class_uses_the_system_class_name_and_review_flag():
    text = """class-map type network-qos match-any c-8q-nq7
 match qos-group 7
policy-map type network-qos NQ-8Q
 class type network-qos c-8q-nq7
  pause pfc-cos 7
system qos
 service-policy type network-qos NQ-8Q
"""
    result = check_device("nxos", text, readback=translate("nxos", parse("nxos", text)))
    assert result.candidate.round_trip
    assert not result.candidate.unresolved
    assert "nxos-network-qos-buffer-and-pause-review-required" in result.candidate.issues
    assert result.comparison == "equivalent-model"


@pytest.mark.parametrize(
    "old, new",
    [
        ("pause pfc-cos 3 receive", "pause\n  pfc-cos 3"),
        ("pause pfc-cos 3 receive", "set qos-group 3"),
        (
            "pause pfc-cos 3 receive",
            "random-detect minimum-threshold 20 bytes maximum-threshold 100 bytes",
        ),
        ("pause pfc-cos 3 receive", "bandwidth percent 30"),
        ("match qos-group 3", "match dscp 3"),
        ("system qos\n service-policy type network-qos NQ-POLICY", "system qos"),
        ("system qos", "interface Ethernet1/1"),
        ("service-policy type network-qos", "service-policy type queuing output"),
        ("service-policy type network-qos", "service-policy type network-qos input"),
        ("class type network-qos", "class type queuing"),
    ],
)
def test_network_qos_bad_scope_or_action_rejected(old, new):
    with pytest.raises(ConfigError):
        parse("nxos", POLICY.replace(old, new))


@pytest.mark.parametrize(
    "key,value",
    [
        ("target-kind", "interface"),
        ("target", "Ethernet1/1"),
        ("direction", "input"),
        ("policy-type", "queuing"),
    ],
)
def test_system_policy_attachment_cannot_be_relabelled(key, value):
    candidate = parse("nxos", POLICY)
    candidate[ROOT]["qos"]["qos-service-policy-binding"][0][key] = value
    with pytest.raises(ConfigError):
        translate("nxos", candidate)
