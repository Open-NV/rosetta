"""Verify the guest-only 802.3ad traffic and evidence contract offline."""

import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from lab.vyos.lacp import bundle, probe, report
from opennv_rosetta import parse, translate

SHA = "a" * 64
PREAMBLE = f"start {SHA}\nlogin\nshell\nverified\nstarted\n"
SUCCESS = (
    "readback 1,1,1,1,1,1,1,1\nboth 3 3\nloss0 3 3\nrestored0 3 3\nloss1 3 3\nrestored1 3 3\npass\n"
)
ROOT = Path(__file__).resolve().parents[2] / "lab/vyos/lacp"
CANDIDATE = (ROOT / "candidate.set").read_text("ascii")


def test_guest_archive_is_deterministic_and_rejects_non_guest(tmp_path):
    assert CANDIDATE == probe.CANDIDATE == probe.ALLOWED
    model = parse("vyos", CANDIDATE)
    assert parse("vyos", translate("vyos", model)) == model
    data = bundle.archive()
    assert data == bundle.archive()
    path = tmp_path / "probe.py"
    path.write_bytes(data)
    with zipfile.ZipFile(path) as zipped:
        assert set(zipped.namelist()) == {
            "__main__.py",
            "base_probe.py",
            "projection.py",
            "candidate.set",
        }
        assert zipped.read("candidate.set") == CANDIDATE.encode("ascii")
        assert zipped.read("projection.py") == (ROOT / "projection.py").read_bytes()
        assert zipped.read("__main__.py") == (ROOT / "probe.py").read_bytes()
        assert zipped.read("base_probe.py") == (ROOT.parent / "failover/probe.py").read_bytes()
    result = subprocess.run(
        [sys.executable, "-I", str(path)], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 1 and not result.stderr
    assert result.stdout.split() == ["ROSETTA_STARTED", "ROSETTA_LACP", "fail", "preflight"]


def test_course_and_source_hashes(tmp_path):
    data = bundle.archive()
    (tmp_path / "probe.py").write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    events = SUCCESS
    for event in ("loss0", "restored0", "loss1", "restored1"):
        events = events.replace(f"{event} 3 3", f"carrier {event}\n{event} 3 3")
    for event in ("loss0", "loss1"):
        events = events.replace(f"{event} 3 3", f"{event} 3 3 15 15 15 15")
    (tmp_path / "progress").write_text(PREAMBLE.replace(SHA, digest) + events, encoding="ascii")
    result = report.build_report(tmp_path, 0)
    assert result["probe_sha256"] == digest
    assert result["candidate_sha256"] == hashlib.sha256(CANDIDATE.encode("ascii")).hexdigest()
    assert result["container"]["network"] == "none"
    assert result["physical_failover_asserted"] is False
    (tmp_path / "probe.py").write_bytes(data + b" ")
    with pytest.raises(ValueError):
        report.build_report(tmp_path, 0)


def test_checkpoints_and_traffic_are_directional():
    result = report.decode(PREAMBLE + SUCCESS, SHA, 0)
    assert result["status"] == "pass" and result["configuration_readback_verified"]
    assert result["readback_statement_count"] == 8
    assert [r["phase"] for r in result["observations"]] == [
        "both",
        "loss0",
        "restored0",
        "loss1",
        "restored1",
    ]
    assert [r["selected_local_members"] for r in result["observations"]] == [
        [0, 1],
        [1],
        [0, 1],
        [0],
        [0, 1],
    ]
    assert all(
        r["both_endpoints_synchronized_collecting_distributing"] is True
        and r["local_to_peer_replies"] == r["peer_to_local_replies"] == 3
        for r in result["observations"]
    )


@pytest.mark.parametrize("complete", range(7))
def test_stopped_trial_keeps_only_exact_finished_phases(complete):
    text = PREAMBLE + "".join(SUCCESS.splitlines(keepends=True)[:complete])
    for status, tail in (("incomplete", ""), ("fail", "fail negotiation\n")):
        result = report.decode(text + tail, SHA, 1)
        assert result["status"] == status
        assert len(result["observations"]) == max(0, complete - 1)
        assert result["configuration_readback_verified"] == (complete > 0)


@pytest.mark.parametrize(
    "bad",
    [
        SUCCESS.replace("readback 1", "readback 0"),
        SUCCESS.replace("both 3 3", "both 3 0"),
        SUCCESS.replace("loss0 3 3", "loss0 03 3"),
        SUCCESS.replace("loss0 3 3", "loss1 3 3"),
        SUCCESS.replace("restored1 3 3\n", ""),
        SUCCESS.replace("both 3 3\n", ""),
        SUCCESS.replace("both 3 3", "both 3 3\nboth 3 3"),
        SUCCESS + "pass\n",
        SUCCESS + "extra\n",
        "pass\n",
        "fail confidential-value\n",
    ],
)
def test_invalid_and_unsafe_markers_rejected(bad):
    with pytest.raises(ValueError):
        report.decode(PREAMBLE + bad, SHA, 0)


def test_status_and_probe_identity_required():
    with pytest.raises(ValueError):
        report.decode(PREAMBLE + SUCCESS, "b" * 64, 0)
    with pytest.raises(ValueError):
        report.decode(PREAMBLE + SUCCESS, SHA, 1)


@pytest.mark.parametrize(
    "change",
    ["missing", "duplicate", "extra", "group", "address", "min", "hash", "timer", "untouched"],
)
def test_exact_running_state_requires_all_commands_and_unchanged_ports(change):
    before = [f"set interfaces ethernet eth{i}" for i in range(4)]
    after = before + CANDIDATE.splitlines()
    assert probe.exact_readback(before, after[::-1]) == "1,1,1,1,1,1,1,1"
    if change == "missing":
        after.pop()
    if change == "duplicate":
        after.append(after[-1])
    if change == "extra":
        after.append("set interfaces bonding bond0 mtu 9000")
    if change == "group":
        after[4] = after[4].replace("bond0", "bond1")
    if change == "address":
        after[7] = after[7].replace(".10/", ".9/")
    if change == "min":
        after[9] = after[9].replace("min-links 1", "min-links 2")
    if change == "hash":
        after[10] = after[10].replace("layer2+3", "layer2")
    if change == "timer":
        after[8] = after[8].replace("fast", "slow")
    if change == "untouched":
        after[3] += " disable"
    with pytest.raises(probe.Failed):
        probe.exact_readback(before, after)


def test_carrier_failure_cleans_namespace_without_changing_member_admin_state(monkeypatch):
    seen = []
    monkeypatch.setattr(probe, "preflight", lambda: None)
    monkeypatch.setattr(probe, "configure", lambda: "1,1,1,1,1,1,1,1")
    monkeypatch.setattr(probe, "peer_setup", lambda: None)
    monkeypatch.setattr(probe, "run", lambda args, reason: seen.append(reason))

    def sample(wanted):
        if wanted == (1,):
            raise probe.TrialError("negotiation")
        return []

    monkeypatch.setattr(probe, "sample", sample)
    monkeypatch.setattr(
        probe.base_probe, "_cleanup", lambda created: seen.append(("cleanup", created)) or True
    )
    with pytest.raises(probe.TrialError):
        probe.probe()
    assert seen == ["namespace", ("cleanup", True)]


PAIRED = (
    "readback 1,1,1,1,1,1,1,1\nboth 3 3\n"
    "carrier loss0\nloss0 3 3\ncarrier restored0\nrestored0 3 3\n"
    "carrier loss1\nloss1 3 3\ncarrier restored1\nrestored1 3 3\npass\n"
)


@pytest.mark.parametrize("phase", ("loss0", "restored0", "loss1", "restored1"))
@pytest.mark.parametrize("replacement", ("", "carrier both\n", "carrier private\n", "duplicated"))
def test_paired_events_are_required_in_exact_order(phase, replacement):
    event = "carrier " + phase + "\n"
    if replacement == "duplicated":
        replacement = event * 2
    with pytest.raises(ValueError):
        report.decode(PREAMBLE + PAIRED.replace(event, replacement), SHA, 0, paired=True)


def test_diagnostics_require_failed_negotiation_and_bounded_values():
    prefix = PREAMBLE + PAIRED.split("loss0 3 3", 1)[0]
    partial = report.decode(prefix + "diag 120 1 2 1 2\nfail negotiation\n", SHA, 1, paired=True)
    assert partial["confirmed_carrier_events"] == ["loss0"]
    assert partial["diagnostic"] == {
        "projection_line": 120,
        "local_count": 1,
        "local_up_mask": 2,
        "peer_count": 1,
        "peer_up_mask": 2,
    }
    assert partial["last_step"] == "both" and len(partial["observations"]) == 1
    for bad in ("diag 120 1 2 1 4", "diag 120 1 2 1 2 PRIVATE", "diag 120 7 2 1 3"):
        with pytest.raises(ValueError):
            report.decode(prefix + bad + "\nfail negotiation\n", SHA, 1, paired=True)
    with pytest.raises(ValueError):
        report.decode(prefix + "diag 120 1 2 1 2\npass\n", SHA, 0, paired=True)


def test_unconfirmed_carrier_change_cannot_certify_a_single_member():
    prefix = PREAMBLE + PAIRED.split("carrier loss0", 1)[0]
    failed = report.decode(prefix + "fail carrier\n", SHA, 1, paired=True)
    assert failed["last_step"] == "both" and not failed["confirmed_carrier_events"]
    interrupted = report.decode(prefix + "carrier loss0\n", SHA, 124, paired=True)
    assert interrupted["status"] == "incomplete"
    assert interrupted["confirmed_carrier_events"] == ["loss0"]
    assert interrupted["last_step"] == "both"
    assert "loss0_local_to_peer" not in interrupted["metrics"]


def test_final_mismatch_exports_only_the_projection_and_small_counts(monkeypatch, capsys):
    sample = (
        "PRIVATE\nNumber of ports: 2\nMII Status: up\nMII Status: up\n"
        "MII Status: down\nsystem mac address: 02:00:00:00:00:11\n"
    )
    monkeypatch.setattr(probe, "run", lambda args, reason: sample)
    assert not probe.matched((0,))
    assert not capsys.readouterr().out
    assert not probe.matched((0,), final=True)
    output = capsys.readouterr().out.split()
    assert output[:2] == ["ROSETTA_LACP", "diag"]
    assert 0 < int(output[2]) < 1000
    assert output[3:] == ["2", "1", "2", "1"]


def test_reporter_rechecks_every_withdrawn_state_independently():
    template = PAIRED.replace("loss0 3 3", "loss0 3 3 15 15 15 15")
    template = template.replace("loss1 3 3", "loss1 3 3 - - - -")
    for index in range(4):
        for state in range(256):
            flags = ["15"] * 4
            flags[index] = str(state)
            event = template.replace("15 15 15 15", " ".join(flags))
            if state & 0x30:
                with pytest.raises(ValueError):
                    report.decode(PREAMBLE + event, SHA, 0, paired=True, actors=True)
            else:
                decoded = report.decode(PREAMBLE + event, SHA, 0, paired=True, actors=True)
                assert decoded["status"] == "pass"
                observed = decoded["observations"][1]["withdrawn_actor_states"]
                assert (
                    observed["after" if index >= 2 else "before"]["peer" if index % 2 else "local"]
                    == state
                )
                assert (
                    decoded["observations"][3]["withdrawn_actor_states"]["before"]["peer"] is None
                )
    for invalid in ("256", "999", "PRIVATE", "", "-1"):
        with pytest.raises(ValueError):
            report.decode(
                PREAMBLE + template.replace("15", invalid, 1), SHA, 0, paired=True, actors=True
            )
