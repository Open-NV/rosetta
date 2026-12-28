from types import SimpleNamespace

import pytest

from opennv_rosetta.active_probes import Projection as ProbeProjection
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.xr_reactions import Projection, render, validate


def stmt(command, *parents):
    return SimpleNamespace(command=command, parents=parents)


def add_timeout(projection, operation_id=101):
    assert projection.consume(stmt(f"reaction operation {operation_id}", "ipsla"))
    parent = ("ipsla", f"reaction operation {operation_id}")
    assert projection.consume(stmt("react timeout", *parent))
    react_parent = (*parent, "react timeout")
    assert projection.consume(stmt("action trigger", *react_parent))
    assert projection.consume(stmt("threshold type immediate", *react_parent))


def test_existing_fixture_timeout_reaction_round_trip():
    projection = Projection("iosxr")
    add_timeout(projection)
    data = projection.data()
    assert data == {
        "profile": "iosxr",
        "operation": [
            {
                "id": 101,
                "reaction": [
                    {
                        "type": "timeout",
                        "action": ["trigger"],
                        "threshold-type": {"type": "immediate"},
                    }
                ],
            }
        ],
    }
    assert render("iosxr", data) == (
        "ipsla\n"
        " reaction operation 101\n"
        "  react timeout\n"
        "   action trigger\n"
        "   threshold type immediate\n"
        "  !\n"
        " !\n"
        "!\n"
    )


def test_existing_reaction_native_block_coexists_with_active_probe_dispatch():
    native = """ipsla
 reaction operation 101
  react timeout
   action trigger
   threshold type immediate
"""
    statements = inspect("iosxr", native).statements
    reactions = Projection("iosxr")
    probes = ProbeProjection("iosxr")
    for statement in statements:
        reactions.consume(statement)
        probes.consume(statement)
    assert reactions.data()["operation"][0]["id"] == 101
    assert probes.data() is None


@pytest.mark.parametrize(
    "threshold_command,expected",
    [
        ("threshold type consecutive 16", {"type": "consecutive", "occurrences": 16}),
        ("threshold type xofy 7 9", {"type": "xofy", "x": 7, "y": 9}),
    ],
)
def test_count_threshold_types_round_trip(threshold_command, expected):
    projection = Projection("iosxr")
    parent = ("ipsla", "reaction operation 8")
    assert projection.consume(stmt("reaction operation 8", "ipsla"))
    assert projection.consume(stmt("react timeout", *parent))
    react_parent = (*parent, "react timeout")
    assert projection.consume(stmt("action logging", *react_parent))
    assert projection.consume(stmt(threshold_command, *react_parent))
    assert projection.data()["operation"][0]["reaction"][0]["threshold-type"] == expected


def test_jitter_numeric_thresholds_and_average_mode():
    projection = Projection("iosxr")
    parent = ("ipsla", "reaction operation 432")
    assert projection.consume(stmt("reaction operation 432", "ipsla"))
    assert projection.consume(stmt("react jitter-average source-to-dest", *parent))
    react_parent = (*parent, "react jitter-average source-to-dest")
    assert projection.consume(stmt("action logging", *react_parent))
    assert projection.consume(stmt("threshold type average 8", *react_parent))
    assert projection.consume(stmt("threshold lower-limit 8000 upper-limit 10000", *react_parent))
    reaction = projection.data()["operation"][0]["reaction"][0]
    assert reaction["type"] == "jitter-average source-to-dest"
    assert reaction["threshold-type"] == {"type": "average", "probes": 8}
    assert reaction["threshold"] == {"lower-limit": 8000, "upper-limit": 10000}


def test_trigger_target_pair_round_trips_and_requires_trigger_action():
    projection = Projection("iosxr")
    add_timeout(projection, 1)
    assert projection.consume(stmt("reaction operation 2", "ipsla"))
    assert projection.consume(stmt("react rtt", "ipsla", "reaction operation 2"))
    assert projection.consume(stmt("action logging", "ipsla", "reaction operation 2", "react rtt"))
    assert projection.consume(stmt("reaction trigger 1 2", "ipsla"))
    data = projection.data()
    assert data["trigger"] == [{"source-operation": 1, "target-operation": 2}]
    assert "reaction trigger 1 2\n" in render("iosxr", data)


@pytest.mark.parametrize(
    "command",
    [
        "reaction operation 0",
        "reaction operation 2049",
        "reaction operation 01",
        "reaction operation 10 extra",
    ],
)
def test_operation_id_bound_and_malformed_forms_fail(command):
    with pytest.raises(ConfigError):
        Projection("iosxr").consume(stmt(command, "ipsla"))


@pytest.mark.parametrize(
    "command",
    [
        "threshold type consecutive 0",
        "threshold type consecutive 17",
        "threshold type xofy 0 5",
        "threshold type xofy 8 7",
        "threshold type xofy 1 17",
        "threshold type average 0",
        "threshold type average 17",
        "threshold type immediate extra",
        "threshold type magic",
    ],
)
def test_threshold_type_bounds_and_syntax_fail_closed(command):
    projection = Projection("iosxr")
    assert projection.consume(stmt("reaction operation 11", "ipsla"))
    assert projection.consume(stmt("react rtt", "ipsla", "reaction operation 11"))
    with pytest.raises(ConfigError):
        projection.consume(stmt(command, "ipsla", "reaction operation 11", "react rtt"))


@pytest.mark.parametrize(
    "command",
    [
        "threshold lower-limit 0 upper-limit 5000",
        "threshold lower-limit 5000 upper-limit 5000",
        "threshold lower-limit 1 upper-limit 4294967296",
        "threshold lower-limit 1 upper-limit 4999",
        "threshold lower-limit 1 upper-limit 5000 extra",
    ],
)
def test_numeric_threshold_bounds_and_syntax_fail_closed(command):
    projection = Projection("iosxr")
    assert projection.consume(stmt("reaction operation 12", "ipsla"))
    react = "react jitter-average"
    assert projection.consume(stmt(react, "ipsla", "reaction operation 12"))
    parent = ("ipsla", "reaction operation 12", react)
    with pytest.raises(ConfigError):
        projection.consume(stmt(command, *parent))


def test_average_threshold_is_restricted_to_documented_numeric_reactions():
    projection = Projection("iosxr")
    assert projection.consume(stmt("reaction operation 12", "ipsla"))
    assert projection.consume(stmt("react timeout", "ipsla", "reaction operation 12"))
    with pytest.raises(ConfigError):
        projection.consume(
            stmt(
                "threshold type average 3",
                "ipsla",
                "reaction operation 12",
                "react timeout",
            )
        )


def test_duplicate_operation_reaction_action_threshold_and_trigger_fail():
    projection = Projection("iosxr")
    parent = ("ipsla", "reaction operation 1")
    assert projection.consume(stmt("reaction operation 1", "ipsla"))
    with pytest.raises(ConfigError):
        projection.consume(stmt("reaction operation 1", "ipsla"))
    assert projection.consume(stmt("react timeout", *parent))
    with pytest.raises(ConfigError):
        projection.consume(stmt("react timeout", *parent))
    react_parent = (*parent, "react timeout")
    assert projection.consume(stmt("action trigger", *react_parent))
    with pytest.raises(ConfigError):
        projection.consume(stmt("action trigger", *react_parent))
    assert projection.consume(stmt("threshold type immediate", *react_parent))
    with pytest.raises(ConfigError):
        projection.consume(stmt("threshold type immediate", *react_parent))
    with pytest.raises(ConfigError):
        projection.consume(stmt("reaction trigger 1 1", "ipsla"))


def test_trigger_source_must_have_trigger_action():
    data = {
        "profile": "iosxr",
        "operation": [
            {"id": 1, "reaction": [{"type": "timeout", "action": ["logging"]}]},
        ],
        "trigger": [{"source-operation": 1, "target-operation": 2}],
    }
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"profile": "iosxr", "operation": []},
        {"profile": "iosxr", "operation": [{"id": True, "reaction": []}]},
        {"profile": "iosxr", "operation": [{"id": 2049, "reaction": []}]},
        {
            "profile": "iosxr",
            "operation": [{"id": 1, "reaction": [{"type": "timeout", "action": []}]}],
        },
        {
            "profile": "iosxr",
            "operation": [
                {
                    "id": 1,
                    "reaction": [
                        {"type": "timeout", "action": ["logging"]},
                        {"type": "timeout", "action": ["trigger"]},
                    ],
                }
            ],
        },
        {
            "profile": "iosxr",
            "operation": [{"id": 1, "reaction": [{"type": "timeout", "action": ["exec"]}]}],
        },
    ],
)
def test_direct_model_validation_rejects_invalid_data(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_wrong_profile_and_wrong_scope_fail_closed():
    with pytest.raises(ConfigError):
        Projection("iosxe")
    with pytest.raises(ConfigError):
        Projection("iosxr").consume(
            stmt("reaction operation 55", "interface GigabitEthernet0/0/0/0")
        )


def test_unrelated_statement_is_not_consumed():
    assert not Projection("iosxr").consume(stmt("threshold 300"))
