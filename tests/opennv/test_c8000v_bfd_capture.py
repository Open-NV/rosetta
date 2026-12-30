"""Re-evaluate the fixed Ethernet BFD capture with today's decoder and model."""

import hashlib
import json
from pathlib import Path

from lab.c8000v import replay_bfd
from opennv_rosetta import ROOT, check_device, parse, translate

TRIAL = Path(__file__).resolve().parents[2] / "fixtures/captures/iosxe/c8000v-bfd/trial-1"


def test_bfd_trial_one():
    raw = (TRIAL / "provenance.json").read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "acf7d2d771cf758e49208098b91e632c5da8f8ff90a6b0e9e046014abaebd6a9"
    )
    meta = json.loads(raw)
    assert meta["exit_code"] == 0 and meta["status"] == "observed"
    assert meta["removed"] and not meta["managed_tested"] and not meta["persistence_tested"]
    assert (
        hashlib.sha256(replay_bfd.SOURCE.read_bytes()).hexdigest()
        == meta["runner_sha256"][meta["candidate"]]
    )
    capture = (TRIAL / "projection.psv").read_bytes()
    assert {"projection.psv": hashlib.sha256(capture).hexdigest()} == meta["artifact_sha256"]
    outcomes, statuses = replay_bfd.verify(capture)
    assert outcomes == meta["outcomes"]
    assert set(statuses.values()) == {"accepted"}
    assert {key for key, value in outcomes.items() if value == "observed-stable"} == set(
        statuses
    ) - {"gi2-echo"}
    assert outcomes["gi2-echo"] == "accepted-unobserved"
    assert selected(2) == "interface GigabitEthernet1\ninterface GigabitEthernet2\n"


def selected(column):
    """Reconstruct only positively observed lines in their original port context."""
    capture = (TRIAL / "projection.psv").read_bytes()
    replay_bfd.verify(capture)
    output = []
    for row, (key, parent, command) in zip(
        capture.decode("ascii").splitlines()[1:], replay_bfd.rows(), strict=True
    ):
        parts = row.split("|")
        assert parts[0] == key
        if parts[column] == "1":
            output.append((" " if parent else "") + command)
    return "\n".join(output) + "\n"


def test_bfd_trial_one_retains_explicit_echo_semantics():
    candidate = replay_bfd.SOURCE.read_text(encoding="ascii")
    intended = parse("iosxe", candidate)
    assert parse("iosxe", translate("iosxe", intended)) == intended
    assert selected(3) == selected(4)
    actual = parse("iosxe", selected(3))
    first, second = actual[ROOT]["routing"]["bfd"]["setting"]
    assert [
        (r["interface"], r["transmit-interval-ms"], r["receive-interval-ms"], r["multiplier"])
        for r in (first, second)
    ] == [("GigabitEthernet1", 300, 300, 3), ("GigabitEthernet2", 500, 500, 5)]
    assert first["echo-mode"] is False and "echo-mode" not in second
    a, b = intended[ROOT]["routing"]["bfd"]["setting"]
    assert a == first and b == {**second, "echo-mode": True}
    for snapshot in (selected(3), selected(4)):
        report = check_device("iosxe", candidate, readback=snapshot)
        assert report.comparison == "different"
        assert not report.passed_offline_checks
        assert report.readback.round_trip and report.candidate.round_trip
