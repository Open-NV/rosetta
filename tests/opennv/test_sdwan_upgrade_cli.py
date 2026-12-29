"""Shared CLI accepts only the offline managed SD-WAN workflow plan."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import cli
from opennv_rosetta.sdwan_upgrade import model_to_yang
from tools.qualification import SUPPLEMENT_FILES

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures/supplements/iosxe-sdwan-upgrade.json"


def invoke(path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-sdwan-upgrade", str(path)])
    cli.main()
    return capsys.readouterr().out


def test_cli_checks_flat_plan_and_yang_instance(tmp_path, monkeypatch, capsys):
    flat = json.loads(FIXTURE.read_text(encoding="utf-8"))
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(flat), encoding="utf-8")
    first = json.loads(invoke(path, monkeypatch, capsys))
    assert first == {"offline_plan_valid": True, "plan": flat}
    path.write_text(json.dumps(model_to_yang(flat)), encoding="utf-8")
    second = json.loads(invoke(path, monkeypatch, capsys))
    assert second == first


@pytest.mark.parametrize(
    "payload",
    [
        b'{"private":"not echoed"}',
        b'{"profile":"managed-iosxe-catalyst-sdwan-20.18-workflow",}',
        b"\xffprivate",
        b"{}" * 9000,
    ],
)
def test_cli_rejects_malformed_and_oversized_plans_without_echo(
    tmp_path, monkeypatch, capsys, payload
):
    path = tmp_path / "bad.json"
    path.write_bytes(payload)
    with pytest.raises(SystemExit) as error:
        invoke(path, monkeypatch, capsys)
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out
    assert "not echoed" not in result.err and "private" not in result.err


def test_cli_rejects_unsupported_release_and_veedge_payload(tmp_path, monkeypatch, capsys):
    model = json.loads(FIXTURE.read_text(encoding="utf-8"))
    model["manager_release"] = "20.19.1"
    path = tmp_path / "future.json"
    path.write_text(json.dumps(model), encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        invoke(path, monkeypatch, capsys)
    assert error.value.code == 2
    assert not capsys.readouterr().out
    path.write_text(json.dumps({"deviceType": "vedge", "action": "install"}), encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        invoke(path, monkeypatch, capsys)
    assert error.value.code == 2
    assert not capsys.readouterr().out


def test_qualification_registers_supplement_without_primary_credit():
    assert SUPPLEMENT_FILES[("iosxe_sdwan", "Boot and upgrade")] == (
        "fixtures/supplements/iosxe-sdwan-upgrade.json",
        "docs/managed-upgrade.md",
    )
