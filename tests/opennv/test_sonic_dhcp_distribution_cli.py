"""Replay independent distribution controls through the package and CLI."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, cli, parse
from opennv_rosetta import sonic_dhcp_snooping as snooping

FIXTURES = Path(__file__).parents[2] / "fixtures/distribution"
CASES = [
    row
    for vendor in ("dell", "micas")
    for row in json.loads((FIXTURES / f"sonic-{vendor}.json").read_text())
    if row["feature"] == "DHCP snooping"
]


def invoke(action, profile, data, tmp_path, monkeypatch):
    path = tmp_path / "sample.txt"
    path.write_bytes(data)
    monkeypatch.setattr(
        sys, "argv", ["rosetta", f"{action}-sonic-dhcp-snooping", str(path), profile]
    )
    cli.main()


@pytest.mark.parametrize("row", CASES, ids=lambda row: row["id"])
def test_distribution_oracles_remain_separate_from_config_db(row, tmp_path, monkeypatch, capsys):
    profile = row["profile"]
    assert row["expected"][snooping.ROOT]["profile"] == profile
    assert row["scope"] and row["verification"] and row["assumption"]
    assert row["source"].startswith(
        "https://www.micasnetworks.com/" if profile == "micas-4.4.0" else "https://www.dell.com/"
    )
    with pytest.raises(ConfigError):
        parse("sonic", row["native"])
    invoke("parse", profile, row["native"].encode("ascii"), tmp_path, monkeypatch)
    result = capsys.readouterr()
    assert not result.err and json.loads(result.out) == row["expected"]
    invoke("translate", profile, result.out.encode("ascii"), tmp_path, monkeypatch)
    output = capsys.readouterr()
    assert not output.err
    assert snooping.parse(output.out, profile) == row["expected"]
    assert output.out == snooping.render(row["expected"])
    assert snooping.render(snooping.parse(output.out, profile)) == output.out
    for other in set(snooping.PROFILES) - {profile}:
        with pytest.raises(SystemExit) as error:
            invoke("translate", other, result.out.encode("ascii"), tmp_path, monkeypatch)
        assert error.value.code == 2
        wrong = capsys.readouterr()
        assert not wrong.out and "Cannot read or validate" in wrong.err


@pytest.mark.parametrize("action", ["parse", "translate"])
@pytest.mark.parametrize(
    "raw",
    [
        b"\xffDO-NOT-ECHO",
        b"DO-NOT-ECHO" + b"A" * 65536,
        b"ip dhcp snooping\nip dhcp snooping vlan 100\nDO-NOT-ECHO\n",
        b'{"DO-NOT-ECHO":17,"DO-NOT-ECHO":18}',
    ],
)
def test_malformed_or_oversized_cli_input_has_no_partial_output(
    action, raw, tmp_path, monkeypatch, capsys
):
    with pytest.raises(SystemExit) as error:
        invoke(action, "micas-4.4.0", raw, tmp_path, monkeypatch)
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out and "DO-NOT-ECHO" not in result.err


def test_supplied_trust_and_static_assumptions_are_distinct():
    seen = set()
    for row in CASES:
        assert row["id"] not in seen
        seen.add(row["id"])
        for f in row["expected"][snooping.ROOT]["family"]:
            if f["name"] == "ipv6":
                assert "stateful" in row["assumption"].lower()
            if f.get("verify-mac-address") is False:
                assert "weakens" in row["assumption"]
            if not f.get("trusted-interface"):
                assert "incomplete" in row["assumption"].lower()
            for binding in f.get("binding", []):
                assert binding["vlan"] in f["vlan"]
                assert binding["interface"] not in f.get("trusted-interface", [])


def test_large_numeric_token_is_a_clean_cli_error(tmp_path, monkeypatch, capsys):
    with pytest.raises(SystemExit) as error:
        invoke("translate", "micas-4.4.0", b"1" * 5000, tmp_path, monkeypatch)
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out and "Cannot read or validate" in result.err
