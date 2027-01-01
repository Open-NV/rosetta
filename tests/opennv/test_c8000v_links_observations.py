"""Replay the fixed list of tracked paths without a router or a console log."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lab import batch
from lab.c8000v import replay_routing, routing_report
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.render import normalized

TRIAL = Path(__file__).resolve().parents[2] / "fixtures/captures/iosxe/c8000v-links/trial-1"


def test_ethernet_trial_provenance_and_results(tmp_path):
    description = (TRIAL / "provenance.json").read_bytes()
    assert (
        sha256(description).hexdigest()
        == "3220cc5bef9b60ac62c74ad63b155ab86ef5de53191ace191e91dbbad1979583"
    )
    info = json.loads(description)
    assert info["runner_sha256"][info["candidate"]] == replay_routing.LINKS_SHA256
    assert datetime.fromisoformat(info["started_utc"]) < datetime.fromisoformat(
        info["finished_utc"]
    )
    assert info["platform"] == "iosxe" and info["release"] == "17.18.5"
    assert info["exit_code"] == 0
    assert all(
        info[key + "_tested"] is False for key in ("managed", "forwarding", "peer", "persistence")
    )
    for filename, digest in info["artifact_sha256"].items():
        assert sha256((TRIAL / filename).read_bytes()).hexdigest() == digest
    projection = TRIAL / "projection.txt"
    summary = routing_report.summary(projection, links=True)
    assert info["command_results"] == summary
    assert summary["counts"] == {
        "input": 33,
        "preexisting": 2,
        "rejected": 2,
        "unobserved": 3,
        "unstable": 4,
    }
    assert summary["confirmed"] == 33
    for port in ("wan", "lan"):
        assert summary["by_id"][port] == "preexisting"
    capture = tmp_path / "captures/c8000v-links.psv"
    capture.parent.mkdir()
    capture.write_bytes(projection.read_bytes())
    assert batch.case_counts(batch.Job("c8000v", ("links",)), tmp_path) == {
        "confirmed": summary["confirmed"],
        "grades": summary["counts"],
    }


def test_compare_candidate_and_selected_ethernet_readback():
    candidate = routing_report.assemble({}, links=True)
    selected = routing_report.selected(TRIAL / "projection.txt", links=True)
    assert candidate == (TRIAL / "candidate.cfg").read_text()
    assert selected == (TRIAL / "readback.cfg").read_text()
    assert len(candidate.splitlines()) == 44
    assert len(selected.splitlines()) == 33 + 2
    subset = routing_report.complete_link_subset(TRIAL / "projection.txt")
    assert subset == (TRIAL / "complete-subset.cfg").read_text()
    assert len(subset.splitlines()) == 30
    assert "exit-address-family" not in candidate + selected
    for group in (124, 125, 127):
        assert f"track {group} list" in selected and f"track {group} list" not in subset
    for text in (candidate, subset):
        original = parse("iosxe", text)
        assert normalized(parse("iosxe", translate("iosxe", original))) == normalized(original)
        assert not check_device("iosxe", text).candidate.unresolved
    assert not check_device("iosxe", selected).candidate.round_trip
    flag = "iosxe-asymmetric-carrier-delay-rejected-on-c8000v-17-18-5"
    assert flag in check_device("iosxe", candidate).candidate.issues
    assert flag not in check_device("iosxe", subset).candidate.issues
    assert " carrier-delay msec 250\n" in subset and " carrier-delay up " not in subset
    assert "track 126 list boolean and\n object 122\n object 113\n" in subset
    assert "192.0.2.2 track 121\n" in subset and "198.51.100.2 240\n" in subset


def test_incomplete_members_also_invalidate_dependent_lists_and_routes(tmp_path):
    # Simulate an absent line in each of two otherwise verified groups.
    report = tmp_path / "missing-members.txt"
    lines = (TRIAL / "projection.txt").read_text()
    for key in ("all-primary", "either-primary"):
        assert key + "|accepted|absent|input|input|none" in lines
        lines = lines.replace(
            key + "|accepted|absent|input|input|none", key + "|accepted|absent|absent|absent|none"
        )
    report.write_text(lines)
    selected = routing_report.selected(report, links=True)
    assert "track 126 list" in selected and "192.0.2.2 track 121" in selected
    subset = routing_report.complete_link_subset(report)
    assert all(f"track {group} list" not in subset for group in (121, 122, 126))
    assert "192.0.2.2 track 121" not in subset
    assert "198.51.100.2 240" in subset and "track 123 list" in subset
    assert not check_device("iosxe", subset).candidate.unresolved
