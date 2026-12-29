from __future__ import annotations

import pytest

from opennv_rosetta.change_marker import (
    parse_change_marker,
    render_change_marker,
    validate_change_marker,
)
from opennv_rosetta.model import ConfigError


@pytest.mark.parametrize(
    "native,expected",
    [
        (
            "configure session LAB-CHECK description documentation-only\n",
            {
                "profile": "eos",
                "marker": "config-session-opener",
                "session-name": "LAB-CHECK",
                "description": "documentation-only",
            },
        ),
        (
            "configure session LAB-CHECK\n",
            {"profile": "eos", "marker": "config-session-opener", "session-name": "LAB-CHECK"},
        ),
        (
            "configure session\n",
            {"profile": "eos", "marker": "config-session-opener"},
        ),
        (
            "configure session description planning baseline\n",
            {
                "profile": "eos",
                "marker": "config-session-opener",
                "description": "planning baseline",
            },
        ),
    ],
)
def test_eos_session_opener_variants_are_offline_artifacts(native, expected):
    data = parse_change_marker("eos", native)
    assert data == expected
    assert parse_change_marker("eos", render_change_marker("eos", data)) == data


@pytest.mark.parametrize(
    "native,expected",
    [
        (
            "checkpoint rosettalab description synthetic baseline\n",
            {
                "profile": "nxos",
                "marker": "checkpoint-create",
                "checkpoint-name": "rosettalab",
                "description": "synthetic baseline",
            },
        ),
        (
            "checkpoint stable\n",
            {"profile": "nxos", "marker": "checkpoint-create", "checkpoint-name": "stable"},
        ),
        (
            "checkpoint\n",
            {"profile": "nxos", "marker": "checkpoint-create"},
        ),
        (
            "checkpoint description baseline capture\n",
            {
                "profile": "nxos",
                "marker": "checkpoint-create",
                "description": "baseline capture",
            },
        ),
    ],
)
def test_nxos_checkpoint_creation_variants_round_trip(native, expected):
    data = parse_change_marker("nxos", native)
    assert data == expected
    assert parse_change_marker("nxos", render_change_marker("nxos", data)) == data


@pytest.mark.parametrize(
    "profile,native",
    [
        ("eos", "configure session LAB commit"),
        ("eos", "configure session LAB abort"),
        ("eos", "no configure session LAB"),
        ("eos", "default configure session"),
        ("eos", "configure session LAB\ncommit\n"),
        ("nxos", "checkpoint rosetta-lab description synthetic-baseline"),
        ("nxos", "checkpoint systemConfig"),
        ("nxos", "no checkpoint stable"),
        ("nxos", "rollback running-config checkpoint stable"),
        ("nxos", "delete checkpoint-file"),
        ("nxos", "checkpoint stable description synthetic-baseline"),
    ],
)
def test_actions_invalid_research_syntax_and_ambiguous_inputs_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        parse_change_marker(profile, native)


@pytest.mark.parametrize(
    "profile,data",
    [
        ("eos", {"profile": "eos", "marker": "config-session-opener", "session-name": "bad name"}),
        ("eos", {"profile": "eos", "marker": "config-session-opener", "commit": True}),
        ("nxos", {"profile": "nxos", "marker": "checkpoint-create", "checkpoint-name": "bad-name"}),
        (
            "nxos",
            {"profile": "nxos", "marker": "checkpoint-create", "description": "bad-description"},
        ),
        ("nxos", {"profile": "nxos", "marker": "rollback", "checkpoint-name": "stable"}),
    ],
)
def test_validator_rejects_invalid_or_action_bearing_typed_data(profile, data):
    with pytest.raises(ConfigError):
        validate_change_marker(profile, data)


def test_profile_mismatch_fails_closed():
    data = {"profile": "eos", "marker": "config-session-opener"}
    with pytest.raises(ConfigError):
        render_change_marker("nxos", data)


@pytest.mark.parametrize(
    "profile,base,field,keyword",
    [
        ("eos", "configure session", "session-name", "commit"),
        ("eos", "configure session", "session-name", "ABORT"),
        ("eos", "configure session", "session-name", "com"),
        ("eos", "configure session", "session-name", "description"),
        ("nxos", "checkpoint", "checkpoint-name", "file"),
        ("nxos", "checkpoint", "checkpoint-name", "des"),
    ],
)
def test_action_keywords_cannot_be_encoded_as_a_name(profile, base, field, keyword):
    marker = parse_change_marker(profile, base)
    with pytest.raises(ConfigError):
        parse_change_marker(profile, base + " " + keyword)
    with pytest.raises(ConfigError):
        render_change_marker(profile, {**marker, field: keyword})


def test_nexus_description_limit_counts_characters_including_spaces():
    line = "checkpoint LAB description " + ("a" * 78) + " b"
    assert render_change_marker("nxos", parse_change_marker("nxos", line)) == line + "\n"
    for other in (line + "b", line + "\n\n", line + "\x0c"):
        with pytest.raises(ConfigError):
            parse_change_marker("nxos", other)
