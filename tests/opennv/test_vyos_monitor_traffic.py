"""Check the original ICMP examples and reject unsafe capture operands."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, cli, parse
from opennv_rosetta import vyos_monitor_traffic as traffic

FIXTURE = Path(__file__).parents[2] / "fixtures/supplements/vyos-monitor-traffic.json"
CASES = json.loads(FIXTURE.read_text())


@pytest.mark.parametrize("row", CASES["cases"], ids=lambda row: row["id"])
def test_fixture_models_round_trip(row):
    expected = row["expected"]
    assert traffic.parse(row["native"]) == expected
    rendered = traffic.render(expected)
    assert rendered == row["native"]
    assert traffic.parse(rendered) == expected


@pytest.mark.parametrize("row", CASES["cases"], ids=lambda row: row["id"])
def test_cli_parse_and_translate_round_trip(row, tmp_path, monkeypatch, capsys):
    source = tmp_path / "procedure.txt"
    source.write_text(row["native"], encoding="ascii")
    monkeypatch.setattr(sys, "argv", ["rosetta", "parse-vyos-monitor-traffic", str(source)])
    cli.main()
    parsed = capsys.readouterr()
    assert not parsed.err
    assert json.loads(parsed.out) == row["expected"]
    source.write_text(parsed.out, encoding="ascii")
    monkeypatch.setattr(sys, "argv", ["rosetta", "translate-vyos-monitor-traffic", str(source)])
    cli.main()
    rendered = capsys.readouterr()
    assert not rendered.err
    assert rendered.out == row["native"]


@pytest.mark.parametrize(
    "action,bad",
    [
        (
            "parse-vyos-monitor-traffic",
            "monitor traffic interface any filter 'icmp and host 192.0.2.10'",
        ),
        (
            "parse-vyos-monitor-traffic",
            "monitor traffic interface eth0 filter 'icmp and host 192.0.2.10'; id",
        ),
        (
            "translate-vyos-monitor-traffic",
            '{"opennv-vyos-monitor-traffic:monitor-traffic":{"profile":"vyos","interface":"any"}}',
        ),
    ],
)
def test_cli_rejects_unsupported_targets_and_injection(action, bad, tmp_path, monkeypatch, capsys):
    source = tmp_path / "bad.txt"
    source.write_text(bad, encoding="ascii")
    monkeypatch.setattr(sys, "argv", ["rosetta", action, str(source)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    result = capsys.readouterr()
    assert error.value.code == 2
    assert not result.out
    assert "Cannot read or validate the offline VyOS monitor traffic procedure" in result.err


@pytest.mark.parametrize(
    "bad",
    [
        "monitor traffic interface eth01 filter 'icmp and host 192.0.2.10'",
        "monitor traffic interface any filter 'icmp and host 192.0.2.10'",
        "monitor traffic interface eth0 filter 'tcp and host 192.0.2.10 and port 65536'",
        "monitor traffic interface eth0 filter 'icmp and host 203.0.113.999'",
        "monitor traffic interface eth0 filter 'icmp'",
        "monitor traffic interface eth0 filter 'icmp and net 192.0.2.0/24'",
        "monitor traffic interface eth0 filter 'icmp and host 192.0.2.10 or host 198.51.100.20'",
        "monitor traffic interface eth0 save /tmp/../other.pcap filter 'icmp and host 192.0.2.10'",
        "monitor traffic interface eth0 filter 'icmp and host 192.0.2.10'; sudo rm -rf /",
        "monitor traffic interface eth0 filter 'icmp and host 192.0.2.10' && id",
        "monitor traffic interface eth0 filter 'icmp and host 192.0.2.10' `id`",
        "monitor traffic interface eth0 filter 'icmp and host 192.0.2.10'\nshow version",
        "tcpdump -i eth0 icmp",
    ],
)
def test_parser_rejects_unsupported_and_injected_commands(bad):
    with pytest.raises(ConfigError):
        traffic.parse(bad)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda root: root.update(profile="iosxe"),
        lambda root: root.update(interface="eth1.4095"),
        lambda root: root["filter"].update(protocol="icmp6"),
        lambda root: root["filter"].update(**{"peer-address": "203.0.113.9/24"}),
        lambda root: root.update(**{"save-path": "/tmp/../other.pcap"}),
        lambda root: root.update(foreground=False),
        lambda root: root.update(extra="set system host-name injected"),
    ],
)
def test_model_rejects_bad_values_and_cross_profile_data(mutation):
    candidate = deepcopy(CASES["cases"][0]["expected"])
    mutation(candidate[traffic.ROOT])
    with pytest.raises(ConfigError):
        traffic.validate(candidate)


@pytest.mark.parametrize("profile", ["vyos", "ios", "iosxe", "nxos", "eos"])
def test_operational_command_is_not_primary_configuration(profile):
    native = CASES["cases"][0]["native"]
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_model_rejects_foreground_and_save_destination_together():
    candidate = deepcopy(CASES["cases"][0]["expected"])
    candidate[traffic.ROOT]["save-path"] = traffic.SAVE_PATH
    with pytest.raises(ConfigError):
        traffic.validate(candidate)
