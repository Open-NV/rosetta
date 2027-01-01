"""Offline named sessions must preserve edit order, explicit exits and decisions."""

import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from opennv_rosetta import (
    ConfigError,
    audit_eos_session,
    parse,
    parse_eos_session,
    render_eos_session,
)
from opennv_rosetta.audit import audit
from opennv_rosetta.cli import main
from opennv_rosetta.model import ROOT

ROOT_DIR = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT_DIR / "fixtures/sessions/eos.json").read_bytes())
PENDING = CASES[0]["native"]
CONFIRMED = CASES[1]["native"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_sessions_round_trip_only_as_explicit_transactions(case):
    native = case["native"]
    session = parse_eos_session(native.replace("\n", "\r\n"))
    assert asdict(session) == case["expected"]
    assert render_eos_session(session) == native
    assert parse_eos_session(native.rstrip("\n")) == session
    with pytest.raises(ConfigError):
        parse("eos", native)
    regular = audit("eos", native)
    assert not regular.accepted and "separate-eos-session" in regular.issues
    result = audit_eos_session(native)
    assert result["deployment_blocked"] and result["round_trip"]
    assert result["running_snapshot"] == "unavailable"
    assert result["boundary"] == session.boundary
    assert result["follow_up"] == session.follow_up
    assert result["timer_seconds"] == session.timer_seconds


@pytest.mark.parametrize(
    "native",
    [
        "",
        "configure session LAB\ncommit\n",
        "configure session LAB\nexit\nend\n",
        PENDING.replace(" LAB-EXPIRE", ""),
        PENDING.replace("LAB-EXPIRE", "comm"),
        PENDING.replace("00:00:30", "00:00:00"),
        PENDING.replace("00:00:30", "00:60:00"),
        PENDING.replace("00:00:30", "00:00:60"),
        PENDING.replace("00:00:30", "0:00:30"),
        PENDING.replace("00:00:30", "00:00:30 extra"),
        PENDING.replace("exit\n", ""),
        PENDING.replace("exit\n", "exit\nexit\n"),
        PENDING.replace("exit\n", "end\nexit\n"),
        PENDING.replace("exit\n", "commit\nexit\n"),
        PENDING.replace("exit\n", "do show run\nexit\n"),
        PENDING.replace("exit\n", "shutdown\nshutdown\nexit\n"),
        PENDING.replace("exit\n", "interface Ethernet7\nexit\n"),
        PENDING.replace("exit\n", "configure session OTHER\nexit\n"),
        PENDING.replace("description", "desc"),
        PENDING.replace("STAGED", "STAGED;commit"),
        PENDING.replace("STAGED", "STAGED\x00"),
        PENDING.replace("STAGED", "STAGED\rcommit"),
        PENDING.replace("STAGED", "STAGED\x1ccommit"),
        PENDING.replace("STAGED", "X" * 65536),
        PENDING + "commit\n",
        PENDING + "abort\n",
        PENDING + PENDING,
        CONFIRMED.replace("LAB-KEEP commit", "OTHER commit"),
        CONFIRMED.replace("LAB-KEEP commit", "LAB-KEEP abort"),
        CONFIRMED.replace("commit timer 00:00:30", "commit"),
        CONFIRMED + "end\n",
    ],
)
def test_bad_boundaries_and_ambiguous_edits_fail_closed(native):
    with pytest.raises(ConfigError):
        parse_eos_session(native)


@pytest.mark.parametrize(
    "changes",
    [
        {"timer_seconds": True},
        {"timer_seconds": 0},
        {"timer_seconds": 360000},
        {"timer_seconds": None},
        {"timer_seconds": "30"},
        {"follow_up": "abort"},
        {"follow_up": "commit\nend"},
        {"boundary": "commit"},
        {"end_in_submode": True},
        {"end_in_submode": 0},
        {"candidate": {ROOT: {}}},
        {"candidate": {"unexpected": {}}},
        {"opener": {"profile": "eos", "marker": "config-session-opener"}},
    ],
)
def test_editing_a_record_never_bypasses_session_validation(changes):
    with pytest.raises(ConfigError):
        render_eos_session(replace(parse_eos_session(PENDING), **changes))


def test_changing_one_value_preserves_expiry_without_inventing_confirmation():
    session = parse_eos_session(PENDING)
    session.candidate[ROOT]["interfaces"]["interface"][0]["config"]["description"] = "SECOND"
    edited = render_eos_session(replace(session, timer_seconds=100))
    assert edited == PENDING.replace("LAB-SESSION-STAGED", "SECOND").replace("00:00:30", "00:01:40")
    assert "configure session LAB-EXPIRE commit" not in edited


@pytest.mark.parametrize("pair", [(b"", b""), (b" \n", b"X"), (b"X", None), (None, b"Y")])
def test_two_nonempty_snapshots_required(pair):
    with pytest.raises(ConfigError):
        audit_eos_session(PENDING, baseline=pair[0], current=pair[1])


def test_cli_round_trip_and_stale_session_alert(monkeypatch, capsys, tmp_path):
    source = tmp_path / "session.txt"
    model = tmp_path / "session.json"
    opening, current = tmp_path / "opening", tmp_path / "current"
    source.write_text(CONFIRMED)
    opening.write_bytes(b"interface Ethernet7\n description PRIVATE\n")
    current.write_bytes(opening.read_bytes())

    def invoke(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        main()

    invoke("parse-eos-session", source)
    model.write_text(capsys.readouterr().out)
    assert json.loads(model.read_bytes()) == CASES[1]["expected"]
    invoke("translate-eos-session", model)
    assert capsys.readouterr().out == CONFIRMED
    args = ("audit-eos-session", source, "--snapshots", opening, current)
    invoke(*args)
    report = json.loads(capsys.readouterr().out)
    assert report["running_snapshot"] == "unchanged" and report["deployment_blocked"]
    current.write_bytes(opening.read_bytes().replace(b"PRIVATE", b"ANOTHER-OPERATOR"))
    with pytest.raises(SystemExit) as result:
        invoke(*args)
    assert result.value.code == 1
    output = capsys.readouterr()
    for private in ("Ethernet", "PRIVATE", "ANOTHER-OPERATOR", "LAB-KEEP", "STAGED"):
        assert private not in output.out + output.err
    report = json.loads(output.out)
    assert report["running_snapshot"] == "changed"
    assert "rebuild-session-from-current-configuration" in report["reviews"]
    assert report["deployment_blocked"]
    assert report["timer_seconds"] == 30 and report["follow_up"] == "commit"


@pytest.mark.parametrize(
    "action", ["parse-eos-session", "translate-eos-session", "audit-eos-session"]
)
def test_invalid_inputs_do_not_echo_sensitive_values(action, monkeypatch, capsys, tmp_path):
    source = tmp_path / "PRIVATE"
    source.write_text('{"PRIVATE":1,"PRIVATE":2}')
    monkeypatch.setattr(sys, "argv", ["rosetta", action, str(source)])
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out and "PRIVATE" not in captured.err
