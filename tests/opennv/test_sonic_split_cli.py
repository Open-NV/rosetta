"""Offline checks for SONiC per-daemon files and post-restart evidence."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, sonic_split
from opennv_rosetta.cli import main

SOURCE = Path(__file__).resolve().parents[2] / "examples/sonic-split"
RAW = sonic_split.read_directory(SOURCE)
SERVICES = "zebra mgmtd bgpd ripd ripngd eigrpd ospfd ospf6d isisd staticd\n"


def compare(startup=RAW, running=RAW, daemons=SERVICES):
    return sonic_split.check(RAW, startup=startup, running=running, daemons=daemons)


def test_directory_and_json_support_one_file_or_the_full_set(monkeypatch, capsys, tmp_path):
    def invoke(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        main()
        return capsys.readouterr().out

    model = tmp_path / "model.json"
    model.write_text(invoke("parse-sonic-split", SOURCE))
    files = json.loads(invoke("translate-sonic-split", model))
    assert sonic_split.parse(files) == json.loads(model.read_text())
    assert invoke("translate-sonic-split", model, "--file", "bgpd.conf") == files["bgpd.conf"]
    assert invoke("translate-sonic-split", model, "--file", "ripngd.conf") == files["ripngd.conf"]
    content = json.loads(model.read_text())
    del content["isisd.conf"]
    model.write_text(json.dumps(content))
    with pytest.raises(SystemExit) as error:
        invoke("translate-sonic-split", model, "--file", "isisd.conf")
    assert error.value.code == 2
    assert capsys.readouterr().out == ""


def test_missing_unexpected_and_empty_are_distinct():
    assert compare()["passed_known_checks"]
    startup = RAW.copy()
    del startup["ospfd.conf"]
    observed = compare(startup, {**RAW, "ospfd.conf": ""})
    assert observed["issues"] == ["running-ospfd.conf-empty", "startup-ospfd.conf-missing"]
    different = {**RAW, "ospfd.conf": RAW["ospfd.conf"].replace("cost 10", "cost 99")}
    assert compare(different)["issues"] == ["startup-ospfd.conf-different"]
    assert compare(running={**RAW, "ripd.conf": "unsupported value"})["issues"] == [
        "running-ripd.conf-unsupported"
    ]
    extra = sonic_split.check(startup, startup=startup, running=RAW, daemons=SERVICES)
    assert extra["issues"] == ["running-ospfd.conf-unexpected"]


@pytest.mark.parametrize(
    "missing", ["zebra", "mgmtd", "bgpd", "ripd", "ripngd", "eigrpd", "ospfd", "ospf6d", "isisd"]
)
def test_file_and_service_evidence_are_independent(missing):
    result = compare(daemons=" ".join(s for s in SERVICES.split() if s != missing))
    assert not result["passed_known_checks"]
    assert result["issues"] == [f"{missing}-not-responding"]
    assert all(v == {"startup": "matched", "running": "matched"} for v in result["files"].values())


@pytest.mark.parametrize(
    "daemons", ["", "show daemons\n" + SERVICES, "zebra bgpd bgpd", "% Unknown command"]
)
def test_invalid_daemon_output_cannot_establish_restoration(daemons):
    assert compare(daemons=daemons)["issues"] == ["daemon-list-unavailable"]


def test_redacted_report_and_exit_codes(tmp_path, monkeypatch, capsys):
    daemons = tmp_path / "daemons.txt"
    args = [
        "rosetta",
        "check-sonic-split",
        str(SOURCE),
        "--startup",
        str(SOURCE),
        "--running",
        str(SOURCE),
        "--daemons",
        str(daemons),
    ]
    monkeypatch.setattr(sys, "argv", args)
    daemons.write_text(SERVICES)
    main()
    assert json.loads(capsys.readouterr().out)["passed_known_checks"]
    daemons.write_text("zebra mgmtd bgpd\n")
    with pytest.raises(SystemExit) as error:
        main()
    output = capsys.readouterr().out
    assert error.value.code == 1
    assert "ripngd-not-responding" in json.loads(output)["issues"]
    assert all(value not in output for value in ("192.0.2.", "64512", "PARTNER-IN", "Ethernet0"))
    daemons.unlink()
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert str(daemons) not in capsys.readouterr().err


def test_directory_rejects_files_outside_the_requested_scope(tmp_path):
    for name in ("custom.conf", "frr.conf", "bgpd.conf"):
        path = tmp_path / name
        if name == "bgpd.conf":
            path.symlink_to(SOURCE / name)
        else:
            path.write_text("!\n")
        with pytest.raises(ConfigError):
            sonic_split.read_directory(tmp_path)
        path.unlink()
    (tmp_path / "ripd.conf").write_bytes(b"x" * (sonic_split.LIMIT + 1))
    with pytest.raises(ConfigError):
        sonic_split.read_directory(tmp_path)


def test_orphaned_address_row_does_not_mask_a_missing_interface():
    database = json.loads(RAW["config_db.json"])
    del database["INTERFACE"]["Ethernet0"]
    changed = {**RAW, "config_db.json": json.dumps(database)}
    assert compare(changed)["issues"] == ["startup-config_db.json-different"]
    assert compare(running=changed)["issues"] == ["running-config_db.json-different"]
