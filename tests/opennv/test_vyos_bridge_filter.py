"""Strict offline tests for VyOS bridge firewall MAC matching."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_bridge_filter import Projection, render, validate


def _project(text: str) -> Projection:
    projection = Projection("vyos")
    for statement in inspect("vyos", text).statements:
        if not projection.consume(statement):
            raise AssertionError("test input contains an unhandled statement")
    return projection


def test_existing_bridge_mac_filter_fixture_round_trips() -> None:
    path = Path(__file__).parents[2] / "fixtures/research/vyos.json"
    case = next(
        row for row in json.loads(path.read_text()) if row["id"] == "vyos-more-bridge-mac-filter"
    )
    projection = _project(case["native"])
    data = projection.data()
    assert data == {
        "profile": "vyos",
        "filter-set": [
            {
                "hook": "forward",
                "default-action": "drop",
                "bridge-rule": [
                    {
                        "number": 10,
                        "action": "accept",
                        "source-mac-address": "02:00:00:00:12:34",
                        "command-order": ["action", "source-mac-address"],
                    }
                ],
            }
        ],
    }
    assert render("vyos", data) == case["native"] + "\n"


def test_integrated_model_round_trips_existing_bridge_mac_fixture() -> None:
    path = Path(__file__).parents[2] / "fixtures/research/vyos.json"
    case = next(
        row for row in json.loads(path.read_text()) if row["id"] == "vyos-more-bridge-mac-filter"
    )
    model = parse("vyos", case["native"])
    assert "vyos-bridge-filter" in model[ROOT]
    rendered = translate("vyos", model)
    assert parse("vyos", rendered) == model


@pytest.mark.parametrize(
    "source",
    [
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept",
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept\n"
        "set firewall bridge forward filter rule 10 source address 192.0.2.1",
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action jump",
    ],
)
def test_integrated_model_rejects_incomplete_or_unmodeled_rules(source: str) -> None:
    with pytest.raises(ConfigError):
        parse("vyos", source)


def test_multiple_base_hooks_and_source_destination_masks() -> None:
    source = "\n".join(
        [
            "set firewall bridge forward filter default-action drop",
            "set firewall bridge forward filter rule 10 action accept",
            "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:00",
            "set firewall bridge forward filter rule 10 source mac-address-mask ff:ff:ff:ff:ff:00",
            "set firewall bridge input filter default-action accept",
            "set firewall bridge input filter rule 20 action drop",
            "set firewall bridge input filter rule 20 destination mac-address 02:00:00:00:56:78",
            "set firewall bridge input filter rule 20 destination mac-address-mask ff:ff:ff:ff:ff:ff",
        ]
    )
    data = _project(source).data()
    assert data is not None
    assert [row["hook"] for row in data["filter-set"]] == ["forward", "input"]
    assert data["filter-set"][0]["bridge-rule"][0]["source-mac-address-mask"] == (
        "ff:ff:ff:ff:ff:00"
    )
    assert render("vyos", data) == source + "\n"


@pytest.mark.parametrize(
    "line",
    [
        "set firewall bridge forward filter rule 10 source address 192.0.2.1",
        "set firewall bridge forward filter rule 10 protocol arp",
        "set firewall bridge forward filter rule 10 action reject",
        "set firewall bridge forward filter rule 10 action continue",
        "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34 extra",
        "set firewall bridge forward filter rule 0 action drop",
        "set firewall bridge forward filter rule 00010 action drop",
        "set firewall bridge forward filter rule 1000000 action drop",
        "set firewall bridge forward filter default-action reject",
        "delete firewall bridge forward filter rule 10 action",
    ],
)
def test_unsupported_or_malformed_paths_reject(line: str) -> None:
    with pytest.raises(ConfigError):
        _project(
            "set firewall bridge forward filter default-action drop\n"
            "set firewall bridge forward filter rule 10 action accept\n"
            "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34\n"
            + line
        )


@pytest.mark.parametrize(
    "mac",
    [
        "02:00:00:00:12:3",
        "02-00-00-00-12-34",
        "0200.0000.1234",
        "02:00:00:00:12:zz",
        "!02:00:00:00:12:34",
    ],
)
def test_invalid_or_negated_mac_addresses_reject(mac: str) -> None:
    with pytest.raises(ConfigError):
        _project(
            "set firewall bridge forward filter default-action drop\n"
            "set firewall bridge forward filter rule 10 action accept\n"
            f"set firewall bridge forward filter rule 10 source mac-address {mac}"
        )


def test_duplicate_fields_and_action_only_rules_reject() -> None:
    with pytest.raises(ConfigError):
        _project(
            "set firewall bridge forward filter default-action drop\n"
            "set firewall bridge forward filter rule 10 action accept\n"
            "set firewall bridge forward filter rule 10 action drop\n"
            "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34"
        )
    with pytest.raises(ConfigError):
        _project(
            "set firewall bridge forward filter default-action drop\n"
            "set firewall bridge forward filter rule 10 action accept"
        ).data()


def test_incomplete_chain_mask_pair_and_wildcard_mask_reject() -> None:
    with pytest.raises(ConfigError):
        _project("set firewall bridge forward filter default-action drop").data()
    for source in (
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept\n"
        "set firewall bridge forward filter rule 10 source mac-address-mask ff:ff:ff:ff:ff:00",
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept\n"
        "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34\n"
        "set firewall bridge forward filter rule 10 source mac-address-mask 00:00:00:00:00:00",
    ):
        with pytest.raises(ConfigError):
            _project(source).data()


def test_validate_rejects_duplicate_hooks_reordered_rules_and_unknown_data() -> None:
    data = _project(
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept\n"
        "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34"
    ).data()
    assert data is not None
    duplicate = {"profile": "vyos", "filter-set": [*data["filter-set"], data["filter-set"][0]]}
    with pytest.raises(ConfigError):
        validate(duplicate)
    bad_order = json.loads(json.dumps(data))
    bad_order["filter-set"][0]["bridge-rule"][0]["command-order"] = ["action", []]
    with pytest.raises(ConfigError):
        validate(bad_order)
    unknown = {**data, "extra": "would otherwise be dropped"}
    with pytest.raises(ConfigError):
        validate(unknown)
    with pytest.raises(ConfigError):
        render("ios", data)


def test_non_bridge_firewall_commands_are_not_consumed() -> None:
    statement = inspect("vyos", "set firewall ipv4 forward filter default-action drop").statements[
        0
    ]
    assert not Projection("vyos").consume(statement)


def test_non_vyos_profile_rejects() -> None:
    with pytest.raises(ConfigError):
        Projection("ios")
