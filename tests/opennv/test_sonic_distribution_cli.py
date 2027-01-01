"""Vendor fragments must stay in the selected CLI dialect at both file boundaries."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, cli, parse

DIR = Path(__file__).parents[2] / "fixtures/distribution"
PROFILES = ("dell-ospfv3", "dell-poe", "asternos-qinq", "asternos-raguard", "asternos-source-guard")
ROWS = [
    pytest.param(profile, row, id=row["id"])
    for profile in PROFILES
    for row in json.loads((DIR / f"sonic-{profile}.json").read_text())
]


@pytest.mark.parametrize("profile,row", ROWS)
def test_profile_cli_both_directions(profile, row, tmp_path, monkeypatch, capsys):
    with pytest.raises(ConfigError):
        parse("sonic", row["native"])
    for other in PROFILES:
        if other != profile:
            with pytest.raises(ConfigError):
                cli._DISTRIBUTION_COMMANDS["parse-" + other].parse(row["native"])
            with pytest.raises(ConfigError):
                cli._DISTRIBUTION_COMMANDS["translate-" + other].render(row["expected"])
    source = tmp_path / "switch.cfg"
    source.write_text(row["native"])
    monkeypatch.setattr(sys, "argv", ["rosetta", "parse-" + profile, str(source)])
    cli.main()
    result = capsys.readouterr()
    assert not result.err and json.loads(result.out) == row["expected"]
    source.write_text(result.out)
    monkeypatch.setattr(sys, "argv", ["rosetta", "translate-" + profile, str(source)])
    cli.main()
    output = capsys.readouterr()
    assert not output.err and output.out.rstrip("\n") == row["native"]


@pytest.mark.parametrize("action", sorted(cli._DISTRIBUTION_COMMANDS))
@pytest.mark.parametrize(
    "bad",
    [
        b"PRIVATE-TOKEN",
        b"\xffPRIVATE-TOKEN",
        b"PRIVATE-TOKEN" + b"x" * 65536,
        b'{"duplicate":"PRIVATE-TOKEN","duplicate":false}',
    ],
)
def test_cli_errors_are_bounded(action, bad, tmp_path, monkeypatch, capsys):
    path = tmp_path / "bad.cfg"
    path.write_bytes(bad)
    monkeypatch.setattr(sys, "argv", ["rosetta", action, str(path)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out and "PRIVATE-TOKEN" not in result.err


@pytest.mark.parametrize(
    "profile,field,inside",
    [
        ("dell-poe", "port", False),
        ("asternos-raguard", "vlan", False),
        ("asternos-raguard", "interface", False),
        ("asternos-qinq", "stack-rule", True),
        ("asternos-qinq", "clear-stack", True),
    ],
)
def test_reject_empty_lists_that_would_disappear_on_render(profile, field, inside):
    adapter = cli._DISTRIBUTION_COMMANDS["translate-" + profile]
    rows = json.loads((DIR / f"sonic-{profile}.json").read_text())
    for row in rows:
        candidate = row["expected"]
        node = candidate[adapter.ROOT]
        if inside:
            node = node["interface"][0]
        if field not in node:
            node[field] = []
            with pytest.raises(ConfigError):
                adapter.render(candidate)
            return
    pytest.fail("Missing independent list control")


@pytest.mark.parametrize("profile", PROFILES)
def test_distribution_examples_match_installed_cli(profile):
    document = (DIR.parents[1] / "docs" / f"sonic-{profile}.md").read_text()
    native = document.split("```text\n", 1)[1].split("\n```", 1)[0]
    assert f"rosetta parse-{profile} switch.cfg > switch.json" in document
    assert f"rosetta translate-{profile} switch.json > rendered.cfg" in document
    adapter = cli._DISTRIBUTION_COMMANDS["parse-" + profile]
    candidate = adapter.parse(native)
    assert adapter.parse(adapter.render(candidate)) == candidate
