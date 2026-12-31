"""Replay the provisioning files outside the normal EOS device grammar."""

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos.ztp import files, probe
from opennv_rosetta import ConfigError, cli, parse
from opennv_rosetta import eos_ztp_host as ztp

BASE = Path(__file__).resolve().parents[2]
FIXTURES = BASE / "fixtures/host/eos"
CAPTURES = BASE / "fixtures/captures/eos/ztp-boot"


def command(monkeypatch, capsys, name, path):
    monkeypatch.setattr(sys, "argv", ["rosetta", name, str(path)])
    cli.main()
    return capsys.readouterr().out


@pytest.mark.parametrize("file", sorted(FIXTURES.glob("*.json")), ids=lambda p: p.stem)
def test_cli_preserves_a_single_boot_file(file, monkeypatch, tmp_path, capsys):
    rec = json.loads(file.read_text())
    raw = tmp_path / Path(rec["file"]).name
    raw.write_text(rec["contents"])
    target = tmp_path / "typed.json"
    target.write_text(command(monkeypatch, capsys, "parse-eos-ztp", raw))
    data = json.loads(target.read_text())
    if file.name.startswith("flash-"):
        assert data == rec["expected"]
    else:
        assert set(data[ztp.ROOT]) == {"usb"}
        assert "DISABLE" not in target.read_text()
    output = command(monkeypatch, capsys, "translate-eos-ztp", target)
    assert output == rec["contents"]
    assert ztp.parse(output) == data
    with pytest.raises(ConfigError):
        parse("eos", output)


@pytest.mark.parametrize("value", [True, False])
@pytest.mark.parametrize("end", ["", "\n", "\r\n"])
def test_flag_is_explicit_and_canonical(value, end):
    text = f"DISABLE={value}"
    data = ztp.parse(text + end)
    assert data[ztp.ROOT]["flash"]["config"]["disable"] is value
    assert ztp.render(data) == text + "\n"


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        " ",
        "DISABLE=0",
        "DISABLE=true",
        "disable=True",
        "DISABLE=",
        "DISABLE=True\n\n",
        "DISABLE=False\r",
        "DISABLE= True",
        "DISABLE=True # switch",
        "DISABLE=True\nDISABLE=False\n",
        "DISABLE=True\n{}\n",
        'DISABLE=False\nversion: "1.0"\n',
        "hostname switch",
        "zerotouch disable",
        "zerotouch cancel",
        "show zerotouch",
        "DISABLE=True\x00",
        "DISABLE=True; exit",
    ],
)
def test_invalid_and_unrelated_inputs_fail(text):
    with pytest.raises(ConfigError):
        ztp.parse(text)


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        {"flash": {}},
        {"flash": {"config": {}}},
        {"flash": {"config": {"disable": True}}, "usb": {"config": {}}},
        {"flash": {"config": {"disable": True}, "state": {}}},
        {"usb": {"config": {"disable": False}}},
        {"usb": {"config": {"server-ca-certificate": "../test.pem"}}},
        {"usb": {"config": {"enrollment-token": None}}},
        {"usb": {"config": {"version": 1}}},
        {"usb": {"config": {"bootstrap-url": "http://example.invalid/example"}}},
        {"usb": {"config": {"version": "2.0"}}},
        {"flash": {"config": {"disable": False, "timeout": 30}}},
        *({"flash": {"config": {"disable": flag}}} for flag in [None, "True", 0, 1, [], {}]),
    ],
)
def test_invalid_models_fail_closed(data):
    with pytest.raises(ConfigError):
        ztp.render({ztp.ROOT: data})


@pytest.mark.parametrize(
    "action,bad",
    [
        ("parse-eos-ztp", b"DISABLE=PrivateExample"),
        ("parse-eos-ztp", b"\xffPrivateExample"),
        ("translate-eos-ztp", b'{"PrivateExample":null}'),
        ("translate-eos-ztp", b'{"PrivateExample":1,"PrivateExample":2}'),
        ("translate-eos-ztp", b"PrivateExample" + b" " * 65536),
    ],
)
def test_input_errors_do_not_echo_contents(action, bad, tmp_path, monkeypatch, capsys):
    path = tmp_path / "input"
    path.write_bytes(bad)
    with pytest.raises(SystemExit) as error:
        command(monkeypatch, capsys, action, path)
    assert error.value.code == 2
    log = capsys.readouterr()
    assert not log.out and "PrivateExample" not in log.err
    assert "EOS provisioning file" in log.err


def test_stage_only_changes_the_known_private_boot_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(files.os, "umask", lambda mode: None)
    flag = tmp_path / "zerotouch-config"
    flag.write_bytes(files.STATES["factory"][0])
    for old, new in (("factory", "false"), ("false", "absent"), ("absent", "saved")):
        with pytest.raises(ValueError):
            files.stage(tmp_path, old, "factory" if old != "factory" else "absent")
        files.stage(tmp_path, old, new)
        assert files.inputs(tmp_path) == files.STATES[new]
    with pytest.raises(ValueError):
        files.stage(tmp_path, "absent", "saved")


def test_refuse_to_change_unknown_or_linked_inputs(tmp_path):
    other = tmp_path / "other"
    other.write_bytes(files.STATES["factory"][0])
    flag = tmp_path / "zerotouch-config"
    flag.symlink_to(other)
    with pytest.raises(ValueError):
        files.stage(tmp_path, "factory", "false")
    flag.unlink()
    flag.hardlink_to(other)
    with pytest.raises(ValueError):
        files.stage(tmp_path, "factory", "false")
    flag.unlink()
    flag.write_text("OTHER=True\n")
    with pytest.raises(ValueError):
        files.stage(tmp_path, "factory", "false")
    assert flag.read_text() == "OTHER=True\n"
    assert other.read_bytes() == files.STATES["factory"][0]


@pytest.mark.parametrize("flag", [True, False])
@pytest.mark.parametrize("mode", ["Enabled", "Disabled"])
def test_compare_saved_flag_to_reported_mode(flag, mode, monkeypatch, capsys, tmp_path):
    source = tmp_path / "zerotouch-config"
    source.write_text(f"DISABLE={flag}\n")
    status = tmp_path / "status.txt"
    status.write_bytes(f"\r\nZeroTouch Mode: {mode}\r\nScript Exec Timeout: 900\r\n".encode())
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-eos-ztp", str(source), "--status", str(status)]
    )
    expected = "Disabled" if flag else "Enabled"
    if expected == mode:
        cli.main()
    else:
        with pytest.raises(SystemExit) as error:
            cli.main()
        assert error.value.code == 1
    assert json.loads(capsys.readouterr().out) == {
        "configured-mode": expected,
        "reported-mode": mode,
        "script-timeout-seconds": 900,
        "matches": expected == mode,
    }


@pytest.mark.parametrize(
    "mode", ["", "enabled", "Not Disabled", "Disabled\nZeroTouch Mode: Enabled"]
)
def test_unknown_mode_or_mixed_replies_are_not_treated_as_disabled(mode):
    with pytest.raises(ConfigError):
        ztp.parse_status(f"ZeroTouch Mode: {mode}\nScript Exec Timeout: 900\n")


@pytest.mark.parametrize("timeout", ["", "-1", "900 sec", "4294967296", "0\n", "00900", "1\nextra"])
def test_status_cannot_supply_extra_fields_or_guess_timeout_units(timeout):
    raw = f"ZeroTouch Mode: Enabled\nScript Exec Timeout: {timeout}\n"
    if timeout == "0\n":
        assert ztp.parse_status(raw)["script-timeout-seconds"] == 0
    else:
        with pytest.raises(ConfigError):
            ztp.parse_status(raw)


def test_checks_require_a_flash_file_and_redact_unexpected_status(tmp_path, monkeypatch, capsys):
    with pytest.raises(ConfigError):
        ztp.check_flash("{}\n", "ZeroTouch Mode: Enabled\nScript Exec Timeout: 900\n")
    source = tmp_path / "zerotouch-config"
    source.write_text("DISABLE=True\n")
    status = tmp_path / "status"
    status.write_text(
        "ZeroTouch Mode: Enabled\nScript Exec Timeout: 900\n" + "\n" * 500 + "PrivateExample"
    )
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-eos-ztp", str(source), "--status", str(status)]
    )
    with pytest.raises(SystemExit) as error:
        cli.main()
    captured = capsys.readouterr()
    assert error.value.code == 2 and not captured.out and "PrivateExample" not in captured.err


@pytest.mark.parametrize(
    "process,summary,expected",
    [
        ("15 tcpdump", "listening on labmgmt0", 2),
        ("", "listening on labmgmt0\n8 packets captured", 2),
        ("16 tcpdump", "listening on labmgmt0", None),
        ("15 tcpdump", "listening on labdata0", None),
        ("", "unexpected end", None),
    ],
)
def test_observer_missing_is_different_from_observing_no_requests(
    monkeypatch, process, summary, expected
):
    def guest(cid, *args):
        if args[-1].endswith(".log"):
            return (
                summary
                + "\n"
                + "\n".join(
                    f"DHCP-Message Option 53, length 1: {kind}"
                    for kind in ("Discover", "Request", "Discover")
                )
            )
        if args[-1].endswith(".pid"):
            return "15"
        if args[0] == "ps":
            return process
        if args[-1] == "show zerotouch":
            return "ZeroTouch Mode: Enabled\nScript Exec Timeout: 900\n"
        assert args[-1] == "show running-config"
        return ""

    monkeypatch.setattr(probe, "run_guest", guest)
    monkeypatch.setattr(probe, "started", lambda cid: b"start")
    monkeypatch.setattr(probe.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(probe, "check_files", lambda *args: None)
    assert probe.observe("guest", "absent")["discover_count"] == expected


def test_captured_boot_inputs_and_status_are_replayable():
    first = CAPTURES / "trial-1"
    prior = json.loads((first / "provenance.json").read_text())
    assert prior["exit_code"] != 0 and not (first / "boots.json").exists()
    folder = CAPTURES / "trial-2"
    meta = json.loads((folder / "provenance.json").read_text())
    assert meta["exit_code"] == 0
    assert meta["resources"]["network"] == "none"
    assert meta["resources"]["cpus"] == 1 and meta["resources"]["mounts"] == 0
    assert meta["artifacts"] == {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in folder.iterdir()
        if path.name != "provenance.json"
    }
    boots = json.loads((folder / "boots.json").read_text())
    assert [row["state"] for row in boots] == list(files.STATES)
    prior_time = datetime.fromisoformat(meta["started_utc"])
    for row in boots:
        state = row["state"]
        start = datetime.fromisoformat(row["boot"])
        observed = datetime.fromisoformat(row["observed"])
        assert prior_time < start < observed
        prior_time = observed
        flag, saved = files.STATES[state]
        assert row["zerotouch-config"] == (flag.decode() if flag else None)
        assert row["startup-config"] == (saved.decode() if saved else None)
        assert row["saved_hostname_loaded"] is (state == "saved")
        assert row["observer"] == "listening" and row["discover_count"] == 0
        status = (folder / f"{state}.txt").read_text()
        parsed = ztp.parse_status(status)
        assert parsed["script-timeout-seconds"] == row["script_timeout_seconds"] == 900
        assert parsed["mode"] == ("Disabled" if state in {"factory", "saved"} else "Enabled")
        assert (parsed["mode"] == "Disabled") == row["disabled_status"]
        if flag:
            assert ztp.check_flash(flag.decode(), status)["matches"]
            assert ztp.render(ztp.parse(flag.decode())).encode() == flag
        if saved:
            assert parse("eos", saved.decode()) == parse("eos", "hostname ROSETTA-ZTP-SAVED\n")
    assert prior_time.replace(microsecond=0) <= datetime.fromisoformat(meta["finished_utc"])
    assert (BASE / "examples/eos-zerotouch-config.txt").read_text() == boots[0]["zerotouch-config"]
