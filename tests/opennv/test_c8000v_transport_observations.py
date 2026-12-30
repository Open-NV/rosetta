"""Replay just the confirmed settings from one isolated C8000V boot."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lab.c8000v import replay_routing as replay
from lab.c8000v import routing_report as report
from opennv_rosetta import ROOT, check_device, parse

ROOT_DIR = Path(__file__).resolve().parents[2]
TRIAL = ROOT_DIR / "fixtures/captures/iosxe/c8000v-transport/trial-1"


def test_c8000v_routing_projection_evidence():
    description = (TRIAL / "provenance.json").read_bytes()
    assert (
        sha256(description).hexdigest()
        == "76abe7dd68af127ad9c87ebb32f14bbeabf07adfbad064d21f6c0dc6ee300ae8"
    )
    info = json.loads(description)
    assert info["platform"] == "iosxe" and info["release"] == "17.18.5"
    assert info["runner_revision"] == "d968756da683080c7c550b875d039dbf9a45ff5c"
    assert info["runner_sha256"][info["candidate"]] == replay.TRANSPORT_SHA256
    assert datetime.fromisoformat(info["started_utc"]) < datetime.fromisoformat(
        info["finished_utc"]
    )
    assert info["exit_code"] == 0
    assert all(
        info[k + "_tested"] is False for k in ("forwarding", "managed", "persistence", "peer")
    )
    for filename, digest in info["artifact_sha256"].items():
        assert sha256((TRIAL / filename).read_bytes()).hexdigest() == digest
    observed = TRIAL / "projection.txt"
    summary = report.summary(observed, transport=True)
    assert info["command_results"] == summary
    assert summary["confirmed"] == 20
    assert summary["counts"] == {
        "input": 20,
        "preexisting": 1,
        "rejected": 13,
        "skipped": 11,
        "unobserved": 2,
        "unstable": 2,
    }
    selected = report.selected(observed, transport=True)
    assert selected == (TRIAL / "selected.cfg").read_text()
    assert "is-type" not in selected and "metric-style" not in selected
    assert selected.count("interface GigabitEthernet1\n") == 1
    assert "no shutdown" not in selected
    device = parse("iosxe", selected)[ROOT]
    targets = device["network-instances"]["network-instance"][0]["config"]["vpn-targets"]
    assert {(row["family"], row["direction"]): row["value"] for row in targets["target-set"]} == {
        ("ipv4", "export"): ["64512:120"],
        ("ipv4", "import"): ["64512:121"],
        ("ipv6", "export"): ["64512:220"],
        ("ipv6", "import"): ["64512:221"],
    }
    result = check_device("iosxe", report.assemble({}, transport=True), readback=selected)
    assert result.comparison == "different" and result.readback.round_trip
    assert not result.passed_offline_checks


def test_unavailable_routing_features_do_not_get_credit_for_their_parents():
    rows = replay.replay(TRIAL / "projection.txt", transport=True)
    assert rows["cef"] == {"grade": "rejected", "observed": None, "diagnostic": "incomplete"}
    invalid = {
        "mpls-core",
        "ldp-proto",
        "wan-labels",
        "ldp-id",
        "bmp-refresh",
        "bmp",
        "monitor",
        "vpn4",
        "vpn6",
        "ls",
        "ospf-export",
        "isis-export",
    }
    assert {name for name, row in rows.items() if row["diagnostic"] == "invalid"} == invalid
    assert rows["wan"]["grade"] == "preexisting"
    assert rows["isis-type"]["grade"] == rows["isis-metric"]["grade"] == "unstable"
    for name, parent, *_ in replay.plan(transport=True):
        if parent in invalid:
            assert rows[name] == {"grade": "skipped", "observed": None, "diagnostic": "parent"}
