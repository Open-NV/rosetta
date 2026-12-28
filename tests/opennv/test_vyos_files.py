"""Bounded typed support for VyOS local revisions and read-only TFTP."""

import json
import shlex
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_files import consume, lines, validate
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).resolve().parents[2]
FIXTURE = BASE / "fixtures/research/vyos.json"


def _parse(native):
    settings = {}
    for line in native.splitlines():
        assert consume(settings, tuple(shlex.split(line)))
    validate(settings)
    return settings


def test_research_fixtures_are_typed_and_renderable():
    fixtures = [r for r in json.loads(FIXTURE.read_text()) if r["id"] == "vyos-tftp-vrf-ipv6-port"]
    assert {fixture["id"] for fixture in fixtures} == {"vyos-tftp-vrf-ipv6-port"}
    for fixture in fixtures:
        settings = _parse(fixture["native"])
        assert list(lines(settings)) == fixture["native"].splitlines()


def test_existing_readonly_tftp_example_remains_supported():
    fixtures = json.loads((BASE / "fixtures/research/vyos.json").read_text(encoding="utf-8"))
    native = next(row["native"] for row in fixtures if row["id"] == "vyos-tftp-readonly-root")
    settings = _parse(native)
    assert settings == {
        "tftp-server": {
            "directory": "/config/tftpboot",
            "tftp-listener": [{"address": "192.0.2.1"}],
        }
    }
    assert list(lines(settings)) == native.splitlines()


@pytest.mark.parametrize(
    "command",
    [
        "set service tftp-server allow-upload",
        "set service tftp-server script foo",
    ],
)
def test_duplicate_and_unmodeled_commands_are_rejected(command):
    settings = {}
    with pytest.raises(ConfigError):
        for line in command.splitlines():
            consume(settings, tuple(shlex.split(line)))
        validate(settings)


def test_tftp_ipv4_ipv6_and_vrf_listener_lines():
    settings = _parse(
        "set service tftp-server directory /config/tftpboot\n"
        "set service tftp-server listen-address 192.0.2.1\n"
        "set service tftp-server listen-address 2001:db8::1 vrf MGMT\n"
        "set service tftp-server port 6969"
    )
    assert settings["tftp-server"]["tftp-listener"] == [
        {"address": "192.0.2.1"},
        {"address": "2001:db8::1", "vrf": "MGMT"},
    ]
    assert list(lines(settings)) == [
        "set service tftp-server directory '/config/tftpboot'",
        "set service tftp-server listen-address '192.0.2.1'",
        "set service tftp-server listen-address '2001:db8::1' vrf 'MGMT'",
        "set service tftp-server port '6969'",
    ]


@pytest.mark.parametrize(
    "native",
    [
        "set service tftp-server directory /config/tftpboot",
        "set service tftp-server listen-address 192.0.2.1",
        "set service tftp-server directory /etc/tftp\nset service tftp-server listen-address 192.0.2.1",
        "set service tftp-server directory /config/../etc\nset service tftp-server listen-address 192.0.2.1",
        "set service tftp-server directory /config/tftpboot/\nset service tftp-server listen-address 192.0.2.1",
        "set service tftp-server directory /config/tftpboot\nset service tftp-server listen-address 192.0.2.1/24",
        "set service tftp-server directory /config/tftpboot\nset service tftp-server listen-address fe80::1%eth0",
        "set service tftp-server directory /config/tftpboot\nset service tftp-server listen-address 192.0.2.1 vrf ../BAD",
        "set service tftp-server directory /config/tftpboot\nset service tftp-server listen-address 192.0.2.1\nset service tftp-server listen-address 192.0.2.1 vrf MGMT",
        "set service tftp-server directory /config/tftpboot\nset service tftp-server listen-address 192.0.2.1\nset service tftp-server port 0",
        "set service tftp-server directory /config/tftpboot\nset service tftp-server listen-address 192.0.2.1\nset service tftp-server port 65536",
    ],
)
def test_invalid_tftp_settings_are_rejected(native):
    settings = {}
    with pytest.raises(ConfigError):
        for line in native.splitlines():
            consume(settings, tuple(shlex.split(line)))
        validate(settings)


@pytest.mark.parametrize(
    "settings",
    [
        {"commit-revisions": True},
        {"commit-revisions": 65536},
        {"unmodeled": True},
        {"tftp-server": {"directory": "/config/tftpboot", "listen-address": []}},
        {
            "tftp-server": {
                "directory": "/config/tftpboot",
                "tftp-listener": [{"address": "192.0.2.1", "vrf": "bad name"}],
            }
        },
        {
            "tftp-server": {
                "directory": "/config/tftpboot",
                "tftp-listener": [{"address": "192.0.2.1"}],
                "allow-upload": True,
            }
        },
    ],
)
def test_external_typed_model_is_strict(settings):
    with pytest.raises(ConfigError):
        validate(settings)


def test_unrelated_command_is_not_consumed():
    assert consume({}, ("set", "service", "ssh", "port", "2222")) is False
    assert consume({}, ("set", "system", "config-management", "commit-revisions", "20")) is False
    assert (
        consume({}, ("set", "system", "config-management", "commit-archive", "location")) is False
    )


def test_service_binding_and_global_revision_count_have_independent_scopes():
    config = """set system config-management commit-revisions 35
set service tftp-server directory /config/tftpboot
set service tftp-server listen-address 2001:db8::3 vrf PARTNER
set service tftp-server listen-address 192.0.2.3
"""
    doc = parse("vyos", config)
    assert doc[ROOT]["system"]["config"]["vyos-commit-revisions"] == 35
    assert len(doc[ROOT]["vyos-files"]["tftp-server"]["tftp-listener"]) == 2
    rendered = translate("vyos", doc)
    assert parse("vyos", rendered) == doc
    assert require_valid(rendered).valid
    assert [issue.code for issue in check_references(doc)] == ["tftp-vrf"]
    with pytest.raises(ConfigError):
        translate("ios", doc)
    with pytest.raises(ConfigError):
        merge(parse("vyos", config.replace("192.0.2.3", "192.0.2.4")), doc)
