"""Replay success and failure streams for the isolated VyOS BFD guest."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.c8000v.bfd_path import PLAN, TALLIES
from lab.vyos.bfd_static import bundle, probe, report

FIXTURES = Path(__file__).parents[2] / "fixtures"


def synthetic():
    # Reuse a measured packet series only as test input to the offline decoder.
    measured = json.loads(
        (FIXTURES / "captures/eos/bfd/static/trial-3/observations.json").read_bytes()
    )
    series = measured["packets"]["series"]
    encoded = probe.masks(probe.candidate().splitlines())
    lines = [
        "start " + hashlib.sha256(bundle.archive()).hexdigest(),
        "login",
        "shell",
        "verified",
        "started",
        "step committed",
        "read " + encoded,
    ]
    for stage, (_, _, state) in PLAN.items():
        lines.append("step " + stage)
        if state:
            data = (
                "up primary-1 primary-1 connected primary primary"
                if state == "up"
                else "down absent backup-200 connected absent backup"
            )
            lines.extend([f"state {stage} {data}"] * 2)
    for name, row in series.items():
        lines.append("row " + name + " " + ",".join(str(row[key]) for key in TALLIES))
    return lines + ["result passed", "read " + encoded, "step complete", "exit 0"]


def test_decoder_keeps_scope_and_requires_all_steps():
    lines = synthetic()
    decoded = report.decode("\n".join(lines) + "\n", 0)
    assert decoded["complete"] and decoded["reads"] == [probe.candidate().splitlines()] * 2
    for i in range(len(lines)):
        with pytest.raises(ValueError):
            report.decode("\n".join(lines[:i] + lines[i + 1 :]), 0)


def test_incomplete_commit_retains_bounded_evidence():
    lines = synthetic()[:6]
    failed = report.decode("\n".join(lines + ["fail readback", "exit 1"]), 1)
    assert failed["failure"] == "readback" and not failed["complete"] and not failed["reads"]
    with pytest.raises(ValueError):
        report.decode("\n".join(lines + ["fail unrelated", "exit 1"]), 1)


def test_missing_or_duplicate_read_and_wrong_route_are_rejected():
    lines = synthetic()
    for i, line in enumerate(lines):
        if line.startswith("read "):
            replacements = [line + ",0-0", "read 0-0", "read 0-99999"]
        elif line.startswith("state withdrawn "):
            replacements = [
                line.replace("absent backup-200", "primary-1 backup-200"),
                line.replace("200", "199"),
            ]
        else:
            continue
        for new in replacements:
            with pytest.raises((ValueError, probe.Failed)):
                report.decode("\n".join(lines[:i] + [new] + lines[i + 1 :]), 0)


def test_measured_trial_matches_ordered_serial_contract_and_candidate():
    from opennv_rosetta import check_device, parse
    from opennv_rosetta.vyos_paths import require_valid

    folder = FIXTURES / "captures/vyos/bfd-static/trial-1"
    data = json.loads((folder / "observations.json").read_bytes())
    info = json.loads((folder / "provenance.json").read_bytes())
    assert info["removed"] and info["minisign_verified"] and info["status"] == "verified"
    assert info["iso_sha256"] == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    assert set(info["artifact_sha256"]) == {"readback-1.set", "readback-2.set", "observations.json"}
    for name, digest in info["artifact_sha256"].items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest
    first, second = data["reads"]
    for i, read in enumerate([first, second], 1):
        native = (folder / f"readback-{i}.set").read_text()
        assert native.splitlines() == read
        require_valid(native)
        assert parse("vyos", native) == parse("vyos", probe.candidate())
        assert (
            check_device("vyos", probe.candidate(), readback=native).comparison
            == "equivalent-model"
        )
    raw = [
        "start " + data["probe_sha256"],
        "login",
        "shell",
        "verified",
        "started",
        "step committed",
        "read " + probe.masks(first),
    ]
    for name in PLAN:
        raw.append("step " + name)
        if name in probe.STABLE:
            for state in data["states"][name]:
                raw.append("state " + name + " " + " ".join(state))
    for name in PLAN:
        row = data["series"][name]
        raw.append("row " + name + " " + ",".join(str(row[key]) for key in TALLIES))
    raw += ["result passed", "read " + probe.masks(second), "step complete", "exit 0"]
    assert report.decode("\n".join(raw) + "\n", 0) == data
    for name in ("active", "withdrawn", "recovered"):
        row = data["series"][name]
        assert row["connected_return"] == row["alternate_return"] == row["sent"] == 16
        if name == "withdrawn":
            assert row["backup_return"] == 16 and row["single"] == row["primary"] == 0
        else:
            assert row["primary_return"] == row["single_return"] == 16 and not row["backup"]


@pytest.mark.parametrize("field", ["peer", "status"])
def test_missing_or_multiple_sessions_do_not_pass(field):
    entry = {"peer": "192.0.2.1", "status": "up"}
    assert probe.state_of_peer([entry]) == "up"
    assert probe.state_of_peer([entry, entry]) == "other"
    del entry[field]
    assert probe.state_of_peer([entry]) != "up"


def test_multiple_selected_routes_and_incomplete_kernel_routes_are_not_evidence():
    entry = {
        "selected": True,
        "distance": 1,
        "protocol": "static",
        "nexthops": [{"ip": "192.0.2.1"}],
    }
    prefix = probe.PREFIXES[0]
    assert probe.rib({prefix: [entry, entry]}) == ["other", "absent"]
    assert probe.rib({prefix: [dict(entry, distance=True)]})[0] == "other"
    assert probe.kernel([{"dst": prefix, "dev": "eth1", "gateway": "192.0.2.1"}]) == [
        "missing",
        "other",
        "absent",
    ]
    assert probe.kernel([{"dst": prefix, "dev": "eth0", "nexthops": []}])[1] == "other"
