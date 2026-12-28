"""Offline tests for local IOS and IOS XE configuration archive settings."""

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.archive import cli, lines, validate

ROOT = Path(__file__).parents[2]
IOS_CASES = ROOT / "fixtures/research/ios.json"
IOSXE_CASES = ROOT / "fixtures/research/iosxe.json"


@dataclass(frozen=True)
class Statement:
    parents: tuple[str, ...]
    command: str


def statements(native):
    stack = []
    result = []
    for raw in native.splitlines():
        depth = len(raw) - len(raw.lstrip(" "))
        command = raw.strip()
        if not command:
            continue
        stack = stack[:depth]
        result.append(Statement(tuple(stack), command))
        stack.append(command)
    return result


def parse_fixture(profile, native):
    settings = {}
    for statement in statements(native):
        assert cli(profile, settings, statement), statement
    return settings


def test_synthetic_records_parse_and_render_exactly():
    cases = {
        "ios": json.loads(IOS_CASES.read_text(encoding="utf-8")),
        "iosxe": json.loads(IOSXE_CASES.read_text(encoding="utf-8")),
    }
    ids = {
        "ios": {
            "ios-archive-local-checkpoint-trigger",
            "ios-archive-periodic-local-retention",
            "ios-archive-logger-hidekeys",
            "ios-archive-periodic-write-and-logger",
        },
        "iosxe": {
            "iosxe-archive-bootflash-periodic",
            "iosxe-archive-flash-write-trigger",
            "iosxe-archive-change-log-secure",
            "iosxe-archive-combined-local-policy",
        },
    }
    cases = {
        profile: [row for row in rows if row["id"] in ids[profile]]
        for profile, rows in cases.items()
    }
    assert set(cases) == {"ios", "iosxe"}
    assert [len(rows) for rows in cases.values()] == [4, 4]
    ids = []
    for profile, rows in cases.items():
        for record in rows:
            ids.append(record["id"])
            settings = parse_fixture(profile, record["native"])
            validate(settings)
            assert settings["profile"] == profile
            assert "path" not in settings or settings["path"].startswith(("flash:", "bootflash:"))
            assert (
                "logging enable" not in record["native"] or settings["log-config"]["logging-enable"]
            )
            assert list(lines(profile, settings)) == record["native"].rstrip("\n").splitlines()
    assert len(ids) == len(set(ids))
    assert all(
        not any(
            token in record["native"].lower()
            for token in ("ftp:", "tftp:", "http:", "scp", "copy ", "configure replace")
        )
        for rows in cases.values()
        for record in rows
    )


@pytest.mark.parametrize(
    ("profile", "source", "expected"),
    [
        (
            "ios",
            "archive\n path flash:/config-archive/$h-$t\n maximum 10\n write-memory\n",
            {
                "profile": "ios",
                "path": "flash:/config-archive/$h-$t",
                "maximum": 10,
                "write-memory": True,
            },
        ),
        (
            "iosxe",
            "archive\n path bootflash:LAB-CONFIG\n maximum 5\n log config\n  logging enable\n",
            {
                "profile": "iosxe",
                "path": "bootflash:LAB-CONFIG",
                "maximum": 5,
                "log-config": {"logging-enable": True},
            },
        ),
    ],
)
def test_existing_research_fixture_shapes(profile, source, expected):
    assert parse_fixture(profile, source) == expected


def test_existing_archive_cases_from_published_fixtures():
    for profile, path, record_id in (
        ("ios", IOS_CASES, "ios-archive-config"),
        ("iosxe", IOSXE_CASES, "iosxe-config-archive-log"),
    ):
        rows = json.loads(path.read_text(encoding="utf-8"))
        record = next(row for row in rows if row["id"] == record_id)
        settings = parse_fixture(profile, record["native"])
        assert settings["profile"] == profile
        assert list(lines(profile, settings)) == record["native"].rstrip("\n").splitlines()


@pytest.mark.parametrize(
    ("profile", "path"),
    [
        ("ios", "tftp://192.0.2.10/config"),
        ("ios", "bootflash:ios-only"),
        ("iosxe", "ftp://server/config"),
        ("iosxe", "flash:/../outside"),
        ("iosxe", "flash://server/config"),
        ("iosxe", "flash:/config-$p"),
        ("iosxe", "flash:/"),
    ],
)
def test_cli_rejects_remote_or_malformed_paths(profile, path):
    settings = {}
    assert cli(profile, settings, Statement((), "archive"))
    with pytest.raises(ConfigError):
        cli(profile, settings, Statement(("archive",), f"path {path}"))


@pytest.mark.parametrize(
    "command",
    [
        "maximum 0",
        "maximum 15",
        "maximum 05",
        "time-period 0",
        "time-period 525601",
        "time-period -1",
    ],
)
def test_cli_rejects_out_of_range_archive_numbers(command):
    settings = {"profile": "iosxe"}
    with pytest.raises(ConfigError):
        cli("iosxe", settings, Statement(("archive",), command))


def test_logger_scope_and_duplicates_are_checked():
    settings = {}
    assert cli("iosxe", settings, Statement((), "archive"))
    assert cli("iosxe", settings, Statement(("archive",), "log config"))
    assert cli("iosxe", settings, Statement(("archive", "log config"), "logging enable"))
    assert cli("iosxe", settings, Statement(("archive", "log config"), "hidekeys"))
    with pytest.raises(ConfigError):
        cli("iosxe", settings, Statement(("archive", "log config"), "hidekeys"))
    with pytest.raises(ConfigError):
        cli("iosxe", settings, Statement(("archive",), "log config"))
    assert not cli("iosxe", settings, Statement(("archive", "log config"), "notify syslog"))


def test_archive_head_cannot_be_repeated_or_inferred_from_logger_child():
    settings = {}
    assert cli("ios", settings, Statement((), "archive"))
    with pytest.raises(ConfigError):
        cli("ios", settings, Statement((), "archive"))
    unrelated = {}
    assert not cli("ios", unrelated, Statement(("archive", "log config"), "logging enable"))


@pytest.mark.parametrize(
    "settings",
    [
        {"profile": "ios"},
        {"profile": "iosxe", "maximum": True},
        {"profile": "iosxe", "maximum": 15},
        {"profile": "iosxe", "time-period": 0},
        {"profile": "ios", "path": "bootflash:wrong-profile"},
        {"profile": "iosxe", "path": "flash:/../../bad"},
        {"profile": "iosxe", "write-memory": False},
        {"profile": "iosxe", "log-config": {"logging-enable": False}},
        {"profile": "iosxe", "log-config": {"notify-syslog": True}},
        {"profile": "iosxe", "write-memory": True, "copy": "remote"},
    ],
)
def test_validate_rejects_invalid_settings(settings):
    with pytest.raises(ConfigError):
        validate(settings)


def test_render_requires_source_profile_match():
    with pytest.raises(ConfigError):
        list(lines("ios", {"profile": "iosxe", "path": "bootflash:LAB"}))
