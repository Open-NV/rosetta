"""Replay two independent EIGRP trials, including the known unsafe results."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

from lab.sonic.split.eigrp import recovery
from opennv_rosetta.cli import main

ROOT = Path(__file__).resolve().parents[2] / "fixtures/captures/sonic/split/eigrp-recovery"
PINS = {
    "passive": "2e948bd783c280e075358c54b5ed81ec85f1a0396f24e8ce8d0ac7f9cdfcfedb",
    "both-active": "a051e8b40976be08b41b5fa1d21bbb967fc7cee19dc374a1dc46a6575355a876",
    "earlier": "61fa929835f13e42d48417aa9b8ead49182f9f3d4e7c4932760df6e1fd524404",
}


def capture(name):
    data = (ROOT / (name + ".json")).read_bytes()
    assert hashlib.sha256(data).hexdigest() == PINS[name]
    return json.loads(data)


def test_two_isolated_pairs_overlapped_and_match_converted_inputs():
    reports = []
    names = set()
    for variant in recovery.guest.VARIANTS:
        report = capture(variant)
        reports.append(report)
        args = recovery.arguments(variant)
        assert args[-1] == variant == report["variant"]
        assert args[-3:-1] == [recovery.original(side) for side in ("red", "blue")]
        names.add(recovery.frr_lab.container_name(recovery.OWNER + "." + variant))
    assert len(names) == 2 and recovery.frr_lab.NAME not in names
    assert max(r["started_utc"] for r in reports) < min(r["finished_utc"] for r in reports)


@pytest.mark.parametrize("variant", recovery.guest.VARIANTS)
def test_ethernet4_still_used_after_withdrawal_with_or_without_passive(variant):
    report = capture(variant)
    findings = recovery.issues(report)
    expected = []
    phases = report["observations"]
    for side in ("red", "blue"):
        if variant == "passive":
            expected.extend(
                f"passive/{side}/{code}"
                for code in (
                    "unexpected-neighbor",
                    "unexpected-installed-path",
                    "neighbor-on-passive-interface",
                    "traffic-on-Ethernet4",
                )
            )
        expected.extend(
            f"removed/{side}/{code}"
            for code in (
                "path-without-neighbor",
                "unexpected-installed-path",
                "traffic-on-Ethernet4",
            )
        )
        expected.append(f"disabled/{side}/daemon-exited")
        assert phases["disabled"][side]["daemon_exit"] == -11
        for stage, count in (("baseline", 0), (variant, 13), ("removed", 13), ("reloaded", 0)):
            sample = phases[stage][side]
            assert len(sample["received_at_peer"]["Ethernet4"]) == count
            assert sorted(sum(sample["received_at_peer"].values(), [])) == list(range(1, 25))
        assert phases["baseline"][side]["config"] == phases["removed"][side]["config"]
        assert phases["baseline"][side]["config"] == phases["reloaded"][side]["config"]
    assert sorted(findings) == sorted(expected)


def test_first_trial_incomplete_and_serial_recheck_agrees():
    first, second = capture("earlier")
    assert first["phase"] == "disabled" and "reloaded" not in first["observations"]
    assert second["phase"] == "complete"
    for stage in ("removed", "removed-active"):
        for row in second["observations"][stage].values():
            assert row["issues"] == ["path-without-neighbor", "unexpected-installed-path"]
            assert row["ingress_packets"]["Ethernet4"] == 13


def test_would_reject_missing_and_duplicate_probes():
    report = capture("both-active")
    arrivals = report["observations"]["reloaded"]["blue"]["received_at_peer"]
    arrivals["Ethernet0"].pop()
    assert "reloaded/blue/packet-loss" in recovery.issues(report)
    arrivals["Ethernet4"].append(arrivals["Ethernet0"][0])
    with pytest.raises(ValueError):
        recovery.issues(report)


def test_published_files_are_the_measured_snapshot_and_cli_reports_stale_route(monkeypatch, capsys):
    observed = capture("both-active")["observations"]["removed"]["red"]
    sample = ROOT / "removed"
    assert (sample / "running.cfg").read_text() == observed["config"]
    assert (sample / "neighbors.txt").read_text().split() == observed["table"].split()
    assert json.loads((sample / "kernel.json").read_text()) == observed["kernel"]
    assert json.loads((sample / "frr.json").read_text()) == observed["rib"]
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-sonic-frr-eigrp",
            str(recovery.run.BASE / "red-frr.cfg"),
            "--running",
            str(sample / "running.cfg"),
            "--neighbors",
            str(sample / "neighbors.txt"),
            "--expect-neighbor",
            "Ethernet0=203.0.113.2",
            "--prefix",
            "192.0.2.2/32",
            "--routes",
            str(sample / "kernel.json"),
            "--frr-route",
            str(sample / "frr.json"),
        ],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    result = json.loads(capsys.readouterr().out)
    assert result["deployment_blocked"] is True and result["matched"] is False
    assert result["issues"] == ["path-without-neighbor", "unexpected-installed-path"]
    assert result["installed_paths"] == result["frr_installed_paths"] == 2
