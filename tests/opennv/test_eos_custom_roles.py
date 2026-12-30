from __future__ import annotations

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.eos_roles import Projection, render, validate
from opennv_rosetta.model import ROOT, ConfigError, merge
from opennv_rosetta.model import validate as validate_candidate
from opennv_rosetta.native import inspect
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate

NATIVE = (
    "role LAB-OBSERVER\n"
    "   10 permit mode exec command show clock\n"
    "   20 deny mode exec command reload\n"
    "   30 deny mode config command router\n"
)


def project(text):
    projection = Projection()
    residual = [s for s in inspect("eos", text).statements if not projection.consume(s)]
    return projection.data(), residual


def test_role_round_trip_preserves_rule_sequence_and_three_space_indent():
    data, residual = project(NATIVE)
    assert residual == []
    assert [rule["sequence"] for rule in data["role"][0]["rule"]] == [10, 20, 30]
    assert render("eos", data) == NATIVE
    assert project(render("eos", data))[0] == data


@pytest.mark.parametrize(
    ("rule", "expected"),
    [
        (
            "10 permit command show clock",
            {"sequence": 10, "action": "permit", "command": "show clock"},
        ),
        (
            "20 deny mode config-all command (no |default )?router",
            {
                "sequence": 20,
                "action": "deny",
                "mode": "config-all",
                "command": "(no |default )?router",
            },
        ),
        (
            "30 permit mode if-Vl(1|2) command show vlan",
            {
                "sequence": 30,
                "action": "permit",
                "mode-regex": "if-Vl(1|2)",
                "command": "show vlan",
            },
        ),
    ],
)
def test_documented_mode_and_pattern_forms_are_retained_as_text(rule, expected):
    data, residual = project(f"role LAB-OBSERVER\n   {rule}\n")
    assert residual == []
    assert data["role"][0]["rule"] == [expected]
    assert project(render("eos", data))[0] == data


def test_unsequenced_rules_receive_documented_increment_of_ten():
    data, _ = project(
        "role LAB-OBSERVER\n   permit mode exec command show clock\n   deny mode exec command reload\n"
    )
    assert [row["sequence"] for row in data["role"][0]["rule"]] == [10, 20]


@pytest.mark.parametrize(
    "text",
    [
        "role network-admin\n   10 permit command .*\n",
        "role LAB-OBSERVER\n   10 permit command show clock\n   10 deny command reload\n",
        "role LAB-OBSERVER\n   20 permit command show clock\n   10 deny command reload\n",
        "role LAB-OBSERVER\n   257 deny mode exec command reload\n",
        "role LAB-OBSERVER\n   10 permit mode mystery command show clock\n",
        "role LAB-OBSERVER\n   10 permit mode exec command show clock; bash\n",
        "role LAB-OBSERVER\n   10 permit mode exec command `show clock`\n",
        "role LAB-OBSERVER\n   no 10\n",
        "role LAB-OBSERVER\n   10 permit mode exec command show clock\nrole LAB-OBSERVER\n   20 deny command reload\n",
    ],
)
def test_unsupported_or_ambiguous_native_role_input_fails_closed(text):
    with pytest.raises(ConfigError):
        project(text)


def test_typed_candidate_round_trip_and_review_flag_do_not_assign_user_or_default_role():
    candidate = parse("eos", NATIVE)
    validate_candidate(candidate)
    rendered = translate("eos", candidate)
    assert parse("eos", rendered) == candidate
    device = candidate[ROOT]
    assert "users" not in device and "aaa" not in device
    assert check_device("eos", NATIVE).candidate.issues == (
        "eos-custom-role-assignment-and-command-authorization-review-required",
    )


def test_merge_rejects_custom_role_replacement_as_a_reviewed_unit():
    base = parse("eos", NATIVE)
    changed = parse("eos", NATIVE.replace("show clock", "show version"))
    with pytest.raises(ConfigError, match="Review changes to eos-roles as a unit"):
        merge(changed, base)


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "eos",
            "role": [
                {
                    "name": "network-operator",
                    "rule": [{"sequence": 10, "action": "permit", "mode": "exec", "command": ".*"}],
                }
            ],
        },
        {
            "profile": "eos",
            "role": [
                {"name": "LAB", "rule": [{"sequence": 10, "action": "permit", "command": ""}]}
            ],
        },
        {
            "profile": "eos",
            "role": [
                {
                    "name": "LAB",
                    "rule": [
                        {"sequence": 257, "action": "deny", "mode": "exec", "command": "reload"}
                    ],
                }
            ],
        },
    ],
)
def test_direct_model_rejects_invalid_roles(data):
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize(
    "expression",
    [
        "(",
        "[",
        "]",
        "[^]",
        "a)",
        "a|",
        "a||b",
        "|a",
        "x\\",
        "*",
        "x***",
        "a{5,2}",
        "a{}",
        "a{1",
        "(?i)permit",
    ],
)
def test_malformed_or_unsupported_role_expressions_fail_closed(expression):
    with pytest.raises(ConfigError):
        parse("eos", "role LIMITED\n   10 permit mode exec command " + expression + "\n")


@pytest.mark.parametrize(
    "expression",
    [
        "show interfaces Ethernet1/1",
        "^show vlan [0-9]{1,4}$",
        r"show Ethernet1/1\.12",
        "(show |clear )?interfaces",
        ".*",
    ],
)
def test_inert_pattern_spellings_survive_exactly(expression):
    native = "role LIMITED\n   10 permit mode exec command " + expression + "\n"
    assert translate("eos", parse("eos", native)) == native
