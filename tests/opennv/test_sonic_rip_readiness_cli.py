"""CLI checks for SONiC RIP/RIPng policy and startup readiness."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import cli

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = ROOT / "lab/sonic/rip/partner/partner-a.cfg"
RUNNING = ROOT / "fixtures/captures/sonic/rip/partner/partner-a.cfg"


def invoke(monkeypatch, capsys, startup, running, daemons, *, status=0):
    args = [
        "rosetta",
        "check-sonic-frr-rip",
        str(EXPECTED),
        "--startup",
        str(startup),
        "--running",
        str(running),
        "--daemons",
        str(daemons),
    ]
    monkeypatch.setattr(sys, "argv", args)
    if status:
        with pytest.raises(SystemExit) as error:
            cli.main()
        assert error.value.code == status
    else:
        cli.main()
    output = capsys.readouterr()
    for private in (str(EXPECTED), str(startup), str(running), str(daemons)):
        assert private not in output.out + output.err
    if status == 2:
        assert not output.out
        return
    result = json.loads(output.out)
    assert result["passed_observation_checks"] is (status == 0)
    assert isinstance(result["issues"], list)
    assert bool(result["issues"]) is (status == 1)
    return result


def test_matching_startup_running_and_daemon_readiness(monkeypatch, capsys, tmp_path):
    daemons = tmp_path / "daemons.txt"
    daemons.write_text("zebra mgmtd ripd ripngd\n")
    result = invoke(monkeypatch, capsys, EXPECTED, RUNNING, daemons)
    assert result["startup"] == "matched"
    assert result["running"] == "matched"


def test_wrong_startup_policy_fails(monkeypatch, capsys, tmp_path):
    startup = tmp_path / "startup.cfg"
    startup.write_text(EXPECTED.read_text().replace("version 2", "version 1"))
    daemons = tmp_path / "daemons.txt"
    daemons.write_text("zebra mgmtd ripd ripngd\n")
    result = invoke(monkeypatch, capsys, startup, RUNNING, daemons, status=1)
    assert result["startup"] != "matched"


@pytest.mark.parametrize("missing", ["ripd", "ripngd"])
def test_missing_required_rip_daemon_fails(monkeypatch, capsys, tmp_path, missing):
    daemons = tmp_path / "daemons.txt"
    daemons.write_text(
        " ".join(name for name in ("zebra", "mgmtd", "ripd", "ripngd") if name != missing)
    )
    invoke(monkeypatch, capsys, EXPECTED, RUNNING, daemons, status=1)


def test_unreadable_input_returns_private_error(monkeypatch, capsys, tmp_path):
    missing = tmp_path / "DO-NOT-ECHO.cfg"
    daemons = tmp_path / "daemons.txt"
    daemons.write_text("zebra mgmtd ripd ripngd\n")
    invoke(monkeypatch, capsys, missing, RUNNING, daemons, status=2)
