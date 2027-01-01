"""Replay measured EIGRP routes and the receiving port of each probe without Docker."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.split.eigrp import paths, paths_guest

CAPTURE = Path("fixtures/captures/sonic/split/eigrp-paths")


def trial(n=1):
    return json.loads((CAPTURE / f"run-{n}.json").read_bytes())


def test_repeatable_probe_inputs_and_saved_evidence():
    args = paths.arguments()
    assert args[:2] == ["-I", "-c"]
    assert args[2] == (paths.run.BASE / "paths_guest.py").read_text()
    assert args[3:] == paths.run.arguments()[2:]
    meta = json.loads((CAPTURE / "provenance.json").read_bytes())
    assert meta["image_config_id"] == paths.frr_lab.IMAGE
    assert len(meta["attempts"]) == 2
    for name, digest in meta["artifact_sha256"].items():
        assert hashlib.sha256((CAPTURE / name).read_bytes()).hexdigest() == digest
    for n, run in enumerate(meta["attempts"], 1):
        assert run["removed"] and run["exit_status"] == 1
        assert paths.issues(trial(n)) == run["findings"]
        assert all("readback-differs" not in issue for issue in run["findings"])
    assert "passive-red-readback-differs" in meta["attempts"][0]["initial_findings"]


def test_ingress_does_not_follow_from_the_neighbor_or_route_table():
    report = trial()
    row = report["observations"]["baseline"]["red"]
    arrivals = row["received_at_peer"]
    assert arrivals == {"Ethernet0": list(range(1, paths_guest.COUNT + 1)), "Ethernet4": []}
    assert not any(i.startswith("baseline-") for i in paths.issues(report))
    seq = arrivals["Ethernet0"].pop()
    assert "baseline-red-loss" in paths.issues(report)
    arrivals["Ethernet4"].append(seq)
    assert "baseline-red-traffic-on-Ethernet4" in paths.issues(report)
    arrivals["Ethernet0"].append(seq)
    with pytest.raises(ValueError):
        paths.issues(report)


def test_incomplete_early_or_unstable_samples_do_not_pass():
    data = trial()
    data["phase"] = "removed-18"
    with pytest.raises(ValueError):
        paths.issues(data)
    data = trial()
    sample = data["observations"]["removed-120"]["blue"]
    sample["repeated"] = False
    assert "removed-120-blue-state-changed" in paths.issues(data)
    sample["elapsed_ms"] = 119999
    with pytest.raises(ValueError):
        paths.issues(data)


@pytest.mark.parametrize("attempt", [1, 2])
@pytest.mark.parametrize("side", ["red", "blue"])
def test_packets_crossed_the_link_even_after_the_neighbor_disappeared(attempt, side):
    stages = trial(attempt)["observations"]
    expected = stages["baseline"][side]
    assert list(expected["installed_paths"]) == ["Ethernet0"]
    assert expected["received_at_peer"]["Ethernet4"] == []
    both = stages["passive"][side]
    assert both["neighbors"] == both["installed_paths"]
    assert len(both["received_at_peer"]["Ethernet4"]) == 13
    for delay in (5, 18, 60, 120):
        row = stages[f"removed-{delay}"][side]
        assert row["repeated"] and row["elapsed_ms"] >= delay * 1000
        assert row["config"] == expected["config"]
        assert row["neighbors"] == expected["neighbors"]
        assert row["installed_paths"] == both["installed_paths"]
        assert row["received_at_peer"] == both["received_at_peer"]
