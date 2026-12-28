"""Typed console projection tests using stored native examples and mutation checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.console import Projection, config_db, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect

ROOT = Path(__file__).parents[2]


def fixture_case(platform, case_id):
    rows = json.loads((ROOT / "fixtures" / "research" / f"{platform}.json").read_text())
    return next(row for row in rows if row["id"] == case_id)


def project(platform, native):
    projection = Projection(platform)
    accepted = 0
    for statement in inspect(platform, native).statements:
        accepted += projection.consume(statement)
    return projection, accepted


@pytest.mark.parametrize(
    ("platform", "case_id", "expected_count"),
    [
        ("ios", "ios-console-vty-session-limits", 6),
        ("iosxe", "iosxe-console-timeout", 2),
        ("iosxe", "iosxe-vty-ssh-only", 3),
        ("nxos", "nxos-console-line-timeout", 4),
        ("eos", "eos-console-ssh-idle-timeout", 4),
        ("iosxr", "iosxr-console-vty-aaa-local", 4),
        ("vyos", "vyos-more-console-serial", 1),
        ("sonic", "sonic-more-console-port-serial", 1),
        ("sonic", "sonic-more-console-switch-management", 1),
    ],
)
def test_stored_native_examples_project_and_render(platform, case_id, expected_count):
    native = fixture_case(platform, case_id)["native"]
    projection, accepted = project(platform, native)
    data = projection.data()
    assert accepted == expected_count
    assert data["profile"] == platform
    validate(data)
    rendered = render(platform, data)
    again, _ = project(platform, rendered)
    assert again.data() == data
    if platform == "sonic":
        assert json.loads(rendered) == config_db(data)


def test_ios_combined_fixture_preserves_safe_line_fields():
    native = fixture_case("ios", "ios-console-vty-session-limits")["native"]
    data = project("ios", native)[0].data()
    vty = next(row for row in data["line"] if row["name"] == "vty:0-4")
    assert vty == {
        "name": "vty:0-4",
        "exec-timeout-minutes": 10,
        "exec-timeout-seconds": 0,
        "transport-input": ["ssh"],
        "access-class": "LAB-SSH-SOURCES",
        "access-class-direction": "in",
    }


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "ios",
            "line": [
                {"name": "vty:0-4", "exec-timeout-minutes": 10},
                {"name": "vty:4-8", "exec-timeout-minutes": 5},
            ],
        },
        {"profile": "eos", "line": [{"name": "management-ssh", "idle-timeout-minutes": 0}]},
        {"profile": "ios", "line": [{"name": "console:0", "exec-timeout-minutes": 0}]},
        {"profile": "nxos", "line": [{"name": "vty", "transport-input": ["ssh"]}]},
        {
            "profile": "vyos",
            "line": [{"name": "serial:ttyS0", "speed": 115200, "exec-timeout-minutes": 2}],
        },
        {"profile": "sonic", "remote-console-port": [{"name": 1, "logging-enabled": True}]},
        {"profile": "sonic", "remote-console-port": [{"name": 1, "baud-rate": True}]},
        {"profile": "sonic", "remote-console-port": [{"name": 1, "baud-rate": 230400}]},
        {"profile": "sonic", "remote-console-port": [{"name": 1, "logrotate-count": 101}]},
        {"profile": "sonic", "console-switch": {"enabled": True}},
        {"profile": [], "line": [{"name": "console:0"}]},
        {
            "profile": "ios",
            "line": [{"name": "console:0", "exec-timeout-minutes": 1, "exec-timeout-seconds": 60}],
        },
        {"profile": "nxos", "line": [{"name": "vty", "session-limit": 33}]},
        {"profile": "ios", "line": [{"name": "console:0", "password": "not-allowed"}]},
    ],
)
def test_invalid_or_secret_bearing_data_is_rejected(data):
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize(
    ("platform", "native"),
    [
        ("ios", "line vty 0 4\n password placeholder\n"),
        ("ios", "line vty 0 4\n transport input telnet\n"),
        ("eos", "management ssh\n idle-timeout 0\n"),
        ("sonic", '{"CONSOLE_PORT":{"1":{"logging_enabled":"yes"}}}'),
        ("vyos", "set system console device ttyS0 kernel\n"),
    ],
)
def test_unmodeled_native_commands_fail_closed(platform, native):
    projection = Projection(platform)
    with pytest.raises(ConfigError):
        for statement in inspect(platform, native).statements:
            projection.consume(statement)


def test_profile_mismatch_and_sonic_nonprofile_render_fail():
    data = {"profile": "ios", "line": [{"name": "console:0", "exec-timeout-minutes": 10}]}
    with pytest.raises(ConfigError):
        render("iosxe", data)
    with pytest.raises(ConfigError):
        config_db(data)


def test_invalid_constructor_profile_fails_with_config_error():
    with pytest.raises(ConfigError):
        Projection([])
