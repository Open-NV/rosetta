"""Strict IOS XR L2VPN bridge attachment storm-control tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import Statement, inspect
from opennv_rosetta.xr_storm import Projection, render, validate

NATIVE = """l2vpn
 bridge group LAB-BG
  bridge-domain LAB-BD
   interface HundredGigE0/0/0/0
    storm-control broadcast kbps 4500
"""


def _project(text: str = NATIVE):
    projection = Projection("iosxr")
    unconsumed = []
    for statement in inspect("iosxr", text).statements:
        if not projection.consume(statement):
            unconsumed.append(statement)
    return projection, unconsumed


def test_existing_iosxr_research_case_is_scoped_and_round_trips() -> None:
    rows = json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text())
    native = next(row["native"] for row in rows if row["id"] == "iosxr-storm-control-broadcast")
    projection, unconsumed = _project(native)
    data = projection.data()
    assert [row.command for row in unconsumed] == [
        "l2vpn",
        "bridge group LAB-BG",
        "bridge-domain LAB-BD",
    ]
    assert data == {
        "profile": "iosxr",
        "bridge-group": [
            {
                "name": "LAB-BG",
                "bridge-domain": [
                    {
                        "name": "LAB-BD",
                        "attachment-circuit": [
                            {
                                "interface": "HundredGigE0/0/0/0",
                                "threshold": [{"kind": "broadcast", "unit": "kbps", "rate": 4500}],
                            }
                        ],
                    }
                ],
            }
        ],
    }
    assert render("iosxr", data) == native.rstrip() + "\n"


def test_three_documented_traffic_types_keep_units_and_parent() -> None:
    text = """l2vpn
 bridge group LAB
  bridge-domain BD
   interface HundredGigE0/0/0/0
    storm-control broadcast pps 50
    storm-control multicast kbps 100
    storm-control unknown-unicast pps 160000
"""
    projection, unconsumed = _project(text)
    assert [row.command for row in unconsumed] == [
        "l2vpn",
        "bridge group LAB",
        "bridge-domain BD",
    ]
    data = projection.data()
    attachment = data["bridge-group"][0]["bridge-domain"][0]["attachment-circuit"][0]
    assert attachment["threshold"] == [
        {"kind": "broadcast", "unit": "pps", "rate": 50},
        {"kind": "multicast", "unit": "kbps", "rate": 100},
        {"kind": "unknown-unicast", "unit": "pps", "rate": 160000},
    ]
    assert "storm-control multicast kbps 100" in render("iosxr", data)


def test_unrelated_l2vpn_commands_are_not_consumed() -> None:
    projection, unconsumed = _project(
        """l2vpn
 bridge group LAB
  bridge-domain BD
   interface HundredGigE0/0/0/0
    split-horizon group
"""
    )
    assert [row.command for row in unconsumed] == [
        "l2vpn",
        "bridge group LAB",
        "bridge-domain BD",
        "split-horizon group",
    ]
    assert projection.data() is None


@pytest.mark.parametrize(
    "parents",
    [
        (),
        ("l2vpn",),
        ("l2vpn", "bridge group LAB", "bridge-domain BD"),
        ("l2vpn", "bridge group LAB", "bridge-domain BD", "neighbor 192.0.2.1 pw-id 10"),
        (
            "l2vpn",
            "bridge group LAB",
            "bridge-domain BD",
            "interface HundredGigE0/0/0/0",
            "some other context",
        ),
    ],
)
def test_storm_line_in_wrong_or_incomplete_context_rejects(parents: tuple[str, ...]) -> None:
    projection = Projection("iosxr")
    statement = Statement(1, parents, "storm-control broadcast pps 100")
    with pytest.raises(ConfigError):
        projection.consume(statement)


@pytest.mark.parametrize(
    "command",
    [
        "storm-control broadcast pps 49",
        "storm-control broadcast pps 160001",
        "storm-control multicast kbps 99",
        "storm-control unknown-unicast kbps 1280001",
        "storm-control unicast pps 100",
        "storm-control broadcast pps 100 extra",
        "storm-control broadcast level pps 100",
        "no storm-control broadcast pps 100",
    ],
)
def test_invalid_rates_or_unsupported_command_forms_reject(command: str) -> None:
    statement = Statement(
        1,
        (
            "l2vpn",
            "bridge group LAB",
            "bridge-domain BD",
            "interface HundredGigE0/0/0/0",
        ),
        command,
    )
    with pytest.raises(ConfigError):
        Projection("iosxr").consume(statement)


def test_duplicate_traffic_kind_rejects() -> None:
    projection = Projection("iosxr")
    statements = inspect(
        "iosxr",
        NATIVE + "    storm-control broadcast pps 100\n",
    ).statements
    with pytest.raises(ConfigError):
        for statement in statements:
            projection.consume(statement)


@pytest.mark.parametrize("interface", ["HundredGigE0/0/0/0.10", "Bundle-Ether10", "Vlan100"])
def test_subinterfaces_and_non_ethernet_parents_are_out_of_scope(interface: str) -> None:
    statement = Statement(
        1,
        ("l2vpn", "bridge group LAB", "bridge-domain BD", f"interface {interface}"),
        "storm-control broadcast pps 100",
    )
    with pytest.raises(ConfigError):
        Projection("iosxr").consume(statement)


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"profile": "ios", "bridge-group": []},
        {"profile": "iosxr", "bridge-group": []},
        {"profile": "iosxr", "bridge-group": [{"name": "LAB", "bridge-domain": []}]},
        {
            "profile": "iosxr",
            "bridge-group": [
                {
                    "name": "LAB",
                    "bridge-domain": [
                        {
                            "name": "BD",
                            "attachment-circuit": [
                                {
                                    "interface": "HundredGigE0/0/0/0",
                                    "threshold": [{"kind": [], "unit": {}, "rate": True}],
                                }
                            ],
                        }
                    ],
                }
            ],
        },
    ],
)
def test_typed_data_validation_rejects_incomplete_or_invalid_shapes(data: dict) -> None:
    with pytest.raises(ConfigError):
        validate(data)


def test_typed_attachment_without_any_threshold_rejects() -> None:
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxr",
                "bridge-group": [
                    {
                        "name": "LAB",
                        "bridge-domain": [
                            {
                                "name": "BD",
                                "attachment-circuit": [
                                    {"interface": "HundredGigE0/0/0/0", "threshold": []}
                                ],
                            }
                        ],
                    }
                ],
            }
        )


def test_invalid_render_profile_rejects() -> None:
    projection, _ = _project()
    with pytest.raises(ConfigError):
        render("nxos", projection.data())


@pytest.mark.parametrize(
    "suffix",
    [
        "",
        "\nhostname OTHER",
        "\n   interface HundredGigE0/0/0/1\n    storm-control broadcast kbps 4500",
    ],
)
def test_empty_attachment_never_disappears(suffix):
    from opennv_rosetta import parse

    base = "l2vpn\n bridge group A\n  bridge-domain B\n   interface HundredGigE0/0/0/0"
    with pytest.raises(ConfigError):
        parse("iosxr", base + suffix)
