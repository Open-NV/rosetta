"""Replay the saved C8000V routing probe without access to a device."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lab.c8000v import replay_routing, routing_report
from opennv_rosetta import check_device

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/iosxe/c8000v-routing"


def test_catalyst_routing_trial():
    directory = CAPTURES / "trial-2"
    description = (directory / "provenance.json").read_bytes()
    assert (
        sha256(description).hexdigest()
        == "d245888092a29724bccabbb2516008541fe28d22b5b6ec53bfb9081af7e6cec1"
    )
    info = json.loads(description)
    assert info["runner_revision"] == "d3fc87346bc5e1a4b00c680747dd95811fbb8e4c"
    assert info["runner_sha256"]["lab/c8000v/routing.psv"] == replay_routing.PLAN_SHA256
    assert info["platform"] == "iosxe" and info["release"] == "17.18.5"
    assert (info["exit_code"], info["status"]) == (0, "projection-complete")
    assert info["resources"] == {
        "cpus": 1,
        "container_memory_gib": 6,
        "network": "none",
        "host_mounts": False,
    }
    assert datetime.fromisoformat(info["started_utc"]) < datetime.fromisoformat(
        info["finished_utc"]
    )
    assert all(
        info[key] is False
        for key in ("managed_tested", "peer_tested", "forwarding_tested", "persistence_tested")
    )
    assert info["artifact_sha256"] == {
        file: sha256((directory / file).read_bytes()).hexdigest()
        for file in ("projection.txt", "selected.cfg")
    }
    projection = directory / "projection.txt"
    selected = routing_report.selected(projection)
    assert selected.encode("ascii") == (directory / "selected.cfg").read_bytes()
    summary = routing_report.summary(projection)
    assert summary == info["command_results"]
    assert summary["counts"] == {"alias": 7, "input": 24}
    assert sum(summary["counts"].values()) == len(replay_routing.plan()) == 31
    result = check_device("iosxe", routing_report.assemble({}), readback=selected)
    assert result.comparison == "equivalent-model"
    assert not result.passed_offline_checks


def test_initial_attempt_stopped_at_ipv6_parent_prompt():
    directory = CAPTURES / "trial-1"
    meta = (directory / "provenance.json").read_bytes()
    assert (
        sha256(meta).hexdigest()
        == "bbfa5f45e1a44e04acb8992a4a030dbb8206dbd6698cdd3a8e8845e8c159ccf5"
    )
    record = json.loads(meta)
    assert record["runner_revision"] == "c20d6131e2247d3d76f954562b5679784975d995"
    before = (ROOT / record["candidate"]).read_bytes()
    assert record["runner_sha256"]["lab/c8000v/routing.psv"] == sha256(before).hexdigest()
    assert replay_routing.PLAN.read_bytes().split(b"\n", 1)[1] == before
    assert record["status"] == "incomplete" and record["exit_code"] == 1
    assert record["stopped_at"] == "ipv6" and record["prior_prompt_matches"] == [
        r[0] for r in replay_routing.plan()[1:25]
    ]
    assert record["confirmed"] == record["complete_post_change_reads"] == 0
    assert not (directory / "projection.txt").exists()
