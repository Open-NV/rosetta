import json

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate, validate
from opennv_rosetta.model import ROOT

TRAPS = {
    "COPP_TRAP": {
        "mtu": {
            "trap_ids": "l3_mtu_error,ttl_error",
            "trap_group": "EXCEPTIONS",
            "always_enabled": "true",
        }
    }
}


def test_copp_trap_round_trip_and_review_issue():
    model = parse("sonic", json.dumps(TRAPS))
    row = model[ROOT]["sonic-non-bgp-ops"]["copp-trap"][0]
    assert row == {
        "name": "mtu",
        "trap-id": ["l3_mtu_error", "ttl_error"],
        "trap-group": "EXCEPTIONS",
        "always-enabled": True,
    }
    assert json.loads(translate("sonic", model)) == TRAPS
    checked = check_device("sonic", json.dumps(TRAPS))
    assert "sonic-copp-trap-activation-and-forwarding-review-required" in checked.candidate.issues
    assert [item.code for item in checked.candidate.unresolved] == ["sonic-copp-trap-group"]


@pytest.mark.parametrize(
    "native",
    [
        {"COPP_TRAP": {"mtu": {"trap_ids": "unknown_trap"}}},
        {"COPP_TRAP": {"mtu": {"trap_ids": ""}}},
        {"COPP_TRAP": {"mtu": {"trap_ids": "l3_mtu_error,l3_mtu_error"}}},
        {"COPP_TRAP": {"one": {"trap_ids": "ttl_error"}, "two": {"trap_ids": "ttl_error"}}},
        {"COPP_TRAP": {"bad name": {"trap_ids": "ttl_error"}}},
        {"COPP_TRAP": {"bad|name": {"trap_ids": "ttl_error"}}},
        {"COPP_TRAP": {"mtu": {"trap_ids": "ttl_error", "always_enabled": "yes"}}},
        {"COPP_TRAP": {"mtu": {"trap_ids": "ttl_error", "extra": "x"}}},
    ],
)
def test_invalid_copp_trap_native_config_fails(native):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))


def test_optional_copp_trap_fields_and_disabled_value_round_trip():
    native = {"COPP_TRAP": {"ttl": {"trap_ids": "ttl_error", "always_enabled": "false"}}}
    assert json.loads(translate("sonic", parse("sonic", json.dumps(native)))) == native


def test_malformed_model_and_cross_profile_render_fail():
    model = parse("sonic", json.dumps(TRAPS))
    row = model[ROOT]["sonic-non-bgp-ops"]["copp-trap"][0]
    row["trap-id"].append("ttl_error")
    with pytest.raises(ConfigError):
        validate(model)
    model = parse("sonic", json.dumps(TRAPS))
    with pytest.raises(ConfigError):
        translate("eos", model)


@pytest.mark.parametrize(
    "changes",
    [
        {"pir": "99"},
        {"mode": "sr_tcm", "pir": "120"},
        {"pbs": "109"},
        {"mode": "storm", "yellow_action": "drop"},
        {"mode": "storm", "pbs": "150"},
        {"color": "green"},
        {"green_action": "mirror"},
        {"red_action": "Drop"},
        {"yellow_action": "unknown"},
        {"pbs": "18446744073709551616"},
        {"pir": "01"},
        {"cir": "0", "pir": "100", "cbs": "0"},
        {"pir": "18446744073709551616"},
    ],
)
def test_rate_and_color_constraints(changes):
    group = {
        "mode": "tr_tcm",
        "trap_action": "trap",
        "meter_type": "packets",
        "cir": "100",
        "cbs": "110",
    }
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"COPP_GROUP": {"g": group | changes}}))


@pytest.mark.parametrize("mode", ["sr_tcm", "tr_tcm"])
def test_rate_boundaries_and_explicit_actions_survive(mode):
    max_rate = "18446744073709551615"
    group = {
        "mode": mode,
        "meter_type": "bytes",
        "trap_action": "trap",
        "cir": max_rate,
        "cbs": max_rate,
        "pbs": max_rate,
        "green_action": "forward",
        "yellow_action": "copy",
        "red_action": "drop",
        "color": "aware",
    }
    if mode == "tr_tcm":
        group["pir"] = max_rate
    config = {**TRAPS, "COPP_GROUP": {"EXCEPTIONS": group}}
    native = json.dumps(config)
    assert json.loads(translate("sonic", parse("sonic", native))) == config
    assert not check_device("sonic", native).candidate.unresolved


def test_unassigned_trap_and_its_absent_defaults_are_visible():
    text = json.dumps({"COPP_TRAP": {"sample_packet": {"trap_ids": "sample_packet"}}})
    row = parse("sonic", text)[ROOT]["sonic-non-bgp-ops"]["copp-trap"][0]
    assert row == {"name": "sample_packet", "trap-id": ["sample_packet"]}
    assert "sonic-copp-trap-group-unspecified" in check_device("sonic", text).candidate.issues


def test_conflicting_activation_is_not_silently_merged():
    from opennv_rosetta import merge

    enabled = json.dumps(TRAPS)
    with pytest.raises(ConfigError):
        merge(parse("sonic", enabled), parse("sonic", enabled.replace('"true"', '"false"')))


def test_trap_and_action_vocabulary_is_preserved_without_inferring_installation():
    import re
    from pathlib import Path

    from opennv_rosetta.sonic_ops import POLICER_ACTIONS, TRAP_IDS

    yang = (
        Path(__file__).resolve().parents[2] / "opennv_rosetta/yang/opennv-rosetta.yang"
    ).read_text()
    section = yang.split("container sonic-non-bgp-ops {")[1].split("list copp-group {")[0]
    actions, traps = section.split("list copp-trap {")
    assert set(re.findall(r"enum (\w+);", actions.split("typedef copp-action {")[1])) == set(
        POLICER_ACTIONS
    )
    assert set(re.findall(r"enum (\w+);", traps)) == TRAP_IDS
    assert len(TRAP_IDS) == 42
    for trap_id in sorted(TRAP_IDS):
        sample = {"COPP_TRAP": {"LAB": {"trap_ids": trap_id}}}
        assert json.loads(translate("sonic", parse("sonic", json.dumps(sample)))) == sample
    for value in POLICER_ACTIONS:
        sample = {
            "COPP_GROUP": {
                "LAB": {
                    "meter_type": "bytes",
                    "mode": "sr_tcm",
                    "trap_action": value,
                    "red_action": value,
                }
            }
        }
        assert json.loads(translate("sonic", parse("sonic", json.dumps(sample)))) == sample


def test_empty_group_list_cannot_render_an_empty_table():
    with pytest.raises(ConfigError):
        translate("sonic", {ROOT: {"sonic-non-bgp-ops": {"profile": "sonic", "copp-group": []}}})
