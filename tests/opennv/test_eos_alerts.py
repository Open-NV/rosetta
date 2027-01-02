"""Replay switch observations without needing a licensed image or a running guest."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.link import alerts

CAPTURE = Path("fixtures/captures/eos/interface-events/delivery-1.json")


@pytest.fixture
def samples():
    report = json.loads(CAPTURE.read_text())
    assert report["image"] == "cEOSarm-lab 4.35.8M"
    assert report["seconds_per_transition"] == alerts.WINDOW == 5
    observations = {key: report[key] for key in ("seconds_per_transition", "samples")}
    encoded = (json.dumps(observations, indent=2) + "\n").encode()
    assert hashlib.sha256(encoded).hexdigest() == report["observations_sha256"]
    return report["samples"]


def test_replay_matches_translated_commands_and_catches_rollback(samples):
    alerts.verify(samples)
    commands = alerts.commands()
    assert commands["before"] == []
    assert commands["restored"] == [
        item.replace("no ", "default ", 1) for item in commands["changed"]
    ]
    for phase in ("changed", "restored"):
        assert "interface Ethernet4" not in commands[phase]
    assert samples["changed"]["down"]["snmp"] == [3, 4]
    assert samples["changed"]["up"]["syslog"] == [2, 4]


@pytest.mark.parametrize("direction", ["down", "up"])
@pytest.mark.parametrize(
    "phase,channel,ports",
    [
        ("before", "syslog", [2, 3, 4]),  # No positive control on the port that will be muted.
        ("changed", "confirmed", [2, 3, 4]),  # A silent port never changed state.
        ("changed", "snmp", [3]),  # Unchanged neighbor lost its traps.
        ("changed", "syslog", [1, 2, 4]),  # Both settings applied, still logged.
        ("changed", "snmp", [2, 4]),  # Confused the two independent controls.
        ("changed", "syslog", [2, 4, 4]),  # Duplicate.
        ("restored", "snmp", [3, 4]),  # Failed to undo suppression.
    ],
)
def test_reject_incomplete_or_misdirected_delivery(samples, direction, phase, channel, ports):
    samples[phase][direction][channel] = ports
    with pytest.raises(ValueError, match=phase):
        alerts.verify(samples)


def test_require_actual_port_readback(samples):
    samples["changed"]["settings"]["Ethernet2"] = []
    with pytest.raises(ValueError, match="changed"):
        alerts.verify(samples)


def test_reject_unexpected_rendered_command(monkeypatch):
    monkeypatch.setattr(alerts, "translate", lambda *_: "interface Ethernet4\n shutdown\n")
    with pytest.raises(ValueError, match="unexpected translated"):
        alerts.commands()


def test_refuse_unowned_container_before_exec(monkeypatch, tmp_path):
    def deny(cid):
        raise RuntimeError("not a disposable switch")

    monkeypatch.setattr(alerts, "verify_owned_container", deny)
    with pytest.raises(RuntimeError, match="disposable switch"):
        alerts.run("a" * 64, tmp_path / "result.json")
    assert not list(tmp_path.iterdir())
