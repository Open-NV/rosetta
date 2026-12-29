"""EPC examples are offline operations with distinct command modes and release profiles."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import cisco_ethernet_capture as epc
from opennv_rosetta import cli

ROOT = Path(__file__).resolve().parents[2]
CASES = [("ios-classic-epc", "-ios"), ("iosxe-17-epc", "")]


def invoke(path, action, profile, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["rosetta", action + "-cisco-epc", str(path), profile])
    cli.main()
    return capsys.readouterr().out


@pytest.mark.parametrize("profile,suffix", CASES)
def test_epc_cli_keeps_profile_and_syntax(tmp_path, monkeypatch, capsys, profile, suffix):
    src = ROOT / f"fixtures/operational/cisco-ethernet-capture{suffix}.json"
    flat = json.loads(src.read_bytes())
    program = invoke(src, "translate", profile, monkeypatch, capsys)
    assert program == src.with_suffix(".txt").read_text("ascii")
    assert program in (ROOT / "docs/cisco-ethernet-capture.md").read_text()
    assert "export" not in program and "dump" not in program
    path = tmp_path / "local"
    path.write_text(program)
    encoded = invoke(path, "parse", profile, monkeypatch, capsys)
    assert epc.plan_to_model(json.loads(encoded)) == flat
    path.write_text(encoded)
    assert invoke(path, "translate", profile, monkeypatch, capsys) == program
    other = next(name for name, _ in CASES if name != profile)
    for action, payload in [
        ("parse", program),
        ("translate", encoded),
        ("translate", json.dumps(flat)),
    ]:
        path.write_text(payload)
        with pytest.raises(SystemExit) as exc:
            invoke(path, action, other, monkeypatch, capsys)
        assert exc.value.code == 2
        assert not capsys.readouterr().out


@pytest.mark.parametrize("profile,_suffix", CASES)
@pytest.mark.parametrize("action", ["parse", "translate"])
@pytest.mark.parametrize(
    "body",
    [
        b"private-contents",
        b'{"profile":"private-contents","profile":{}}',
        b"private-contents" + b"x" * 8192,
        b"\xffprivate-contents",
    ],
)
def test_epc_inputs_do_not_echo(tmp_path, monkeypatch, capsys, profile, _suffix, action, body):
    path = tmp_path / "example"
    path.write_bytes(body)
    with pytest.raises(SystemExit) as exc:
        invoke(path, action, profile, monkeypatch, capsys)
    assert exc.value.code == 2
    result = capsys.readouterr()
    assert not result.out and "private-contents" not in result.err
