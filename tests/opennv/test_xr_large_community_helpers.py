import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.xr_large_community import (
    parse_action,
    parse_condition,
    render_action,
    render_condition,
)


@pytest.mark.parametrize("operator", ["matches-any", "matches-every", "matches-within"])
def test_condition_named_reference_round_trip(operator):
    command = f"if large-community {operator} catbert then"
    result = {
        "profile": "iosxr",
        "operator": operator,
        "list-ref": "catbert",
    }
    assert parse_condition(command) == result
    assert render_condition(result) == command


def test_condition_inline_order_and_rendering():
    command = "if large-community matches-any (1:2:3, 5:6:7) then"
    result = {
        "profile": "iosxr",
        "operator": "matches-any",
        "member": ["1:2:3", "5:6:7"],
    }
    assert parse_condition(command) == result
    assert render_condition(result) == command


@pytest.mark.parametrize(
    ("command", "operation", "operand"),
    [
        ("set large-community (1:2:3, 5:6:7)", "replace", {"member": ["1:2:3", "5:6:7"]}),
        ("set large-community catbert additive", "add", {"list-ref": "catbert"}),
        ("set large-community (1:2:3) additive", "add", {"member": ["1:2:3"]}),
        ("delete large-community in catbert", "delete", {"list-ref": "catbert"}),
        ("delete large-community in (1:2:3, 5:6:7)", "delete", {"member": ["1:2:3", "5:6:7"]}),
        ("delete large-community not in catbert", "delete-except", {"list-ref": "catbert"}),
        (
            "delete large-community not in (1:2:3, 5:6:7)",
            "delete-except",
            {"member": ["1:2:3", "5:6:7"]},
        ),
    ],
)
def test_action_round_trip(command, operation, operand):
    result = {"profile": "iosxr", "operation": operation, **operand}
    assert parse_action(command) == result
    assert render_action(result) == command


def test_action_clear_round_trip():
    result = {"profile": "iosxr", "operation": "none"}
    assert parse_action("delete large-community all") == result
    assert render_action(result) == "delete large-community all"


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("if large-community matches-any (*:2:3, 5:*:7) then", ["*:2:3", "5:*:7"]),
        ("delete large-community in (1:*:3) ", ["1:*:3"]),
        ("delete large-community not in (*:*:*)", ["*:*:*"]),
    ],
)
def test_match_and_delete_wildcards_are_preserved(command, expected):
    parsed = (
        parse_condition(command) if command.startswith("if ") else parse_action(command.strip())
    )
    assert parsed["member"] == expected
    assert (
        render_condition(parsed) if command.startswith("if ") else render_action(parsed)
    ) == command.strip()


@pytest.mark.parametrize(
    "command",
    [
        "if large-community matches-any (1:2:3,) then",
        "if large-community matches-any (1:2, 3:4:5) then",
        "if large-community matches-any (1:2:3, 1:2:3) then extra",
        "if large-community in catbert then",
        "if large-community matches-any peeras:2:3 then",
        "if large-community matches-any (1:2:4294967296) then",
        "if large-community matches-any (*:bad:3) then",
        "if large-community matches-any (*:*) then",
    ],
)
def test_condition_rejects_unsupported_or_invalid_forms(command):
    assert parse_condition(command) is None


@pytest.mark.parametrize(
    "command",
    [
        "set large-community additive",
        "set large-community none",
        "set large-community (1:2:3,) additive",
        "set large-community (1:2:4294967296)",
        "set large-community (1:2:3) additive extra",
        "delete large-community (1:2:3)",
        "delete large-community in all",
        "delete large-community in (peeras:2:3)",
        "delete large-community not in none",
        "delete large-community in (*:bad:3)",
    ],
)
def test_action_rejects_unsupported_or_invalid_forms(command):
    assert parse_action(command) is None


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxr", "operator": "matches-any"},
        {"profile": "iosxr", "operator": "matches-any", "member": [], "list-ref": "catbert"},
        {"profile": "iosxr", "operator": "in", "list-ref": "catbert"},
        {"profile": "iosxr", "operator": "matches-any", "member": ["1:2:4294967296"]},
        {"profile": "iosxr", "operator": "matches-any", "member": ["*:4294967296:3"]},
        {"profile": "iosxr", "operator": "matches-any", "member": ["*:bad:3"]},
        {"profile": "iosxr", "operator": "matches-any", "list-ref": "bad name"},
        {"profile": "iosxr", "operator": "matches-any", "list-ref": "catbert", "extra": True},
        {"profile": "iosxr", "operator": [], "list-ref": "catbert"},
    ],
)
def test_render_condition_rejects_invalid_objects(data):
    with pytest.raises(ConfigError):
        render_condition(data)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxr", "operation": "replace"},
        {"profile": "iosxr", "operation": "replace", "member": ["1:2:3"], "list-ref": "catbert"},
        {"profile": "iosxr", "operation": "none", "member": ["1:2:3"]},
        {"profile": "iosxr", "operation": "add", "list-ref": "bad name"},
        {"profile": "iosxr", "operation": "delete", "member": []},
        {"profile": "iosxr", "operation": "delete", "member": ["*:4294967296:3"]},
        {"profile": "iosxr", "operation": [], "member": ["1:2:3"]},
    ],
)
def test_render_action_rejects_invalid_objects(data):
    with pytest.raises(ConfigError):
        render_action(data)
