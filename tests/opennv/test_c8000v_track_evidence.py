"""Original Catalyst tracking evidence and its deployment review boundary."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.c8000v import replay_track as replay
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

BASE = Path(__file__).parents[2]
OUT = BASE / "fixtures/captures/iosxe/c8000v-track"
# Only these digests belong to the historical trial. The follow-up console
# guard is tested separately against simulated prompts.
RECORDED = {
    "lab/c8000v/Dockerfile": "1f77806a6110bd8aea2ee2176fa5fcb8de391e0234b3ec77560925700d55bbb5",
    "lab/c8000v/run-container.sh": "16ebf6359736ad2703acf7fa90af4803c202d4d1f3d64ddec1fcb5160edf373c",
    "lab/c8000v/run.sh": "e9725a0a94d8a8ad401184deb9c693f76053f26f62708ced249e7e0582dad181",
    "lab/c8000v/run-c8000v.exp": "a99a25b19786d55bac4bd7c41c86fa64a921bbb4df714a845afac6184229d6d2",
    "lab/c8000v/run-c8000v-full-readback.exp": "888cad6570635f1a6e673f390fb298da81f7f6b2bb55e538a65307613ee3b54a",
    "lab/c8000v/run-c8000v-tuning.exp": "6da0fb49aa020f9bfef2ade395601f3d0e81feb6823740b96e2f2e9be5694454",
    "lab/c8000v/run-c8000v-track.exp": "46b99450ef5243492e505b73bbcb3dfee1a8892b1aabd60f47f85f6fefffaa6f",
    "lab/c8000v/replay_track.py": "26110e16b6d716fb01177109ce50c00cc6333aea04755c2bb49e86c84729daac",
    "lab/c8000v/track.cfg": "6b5100c391ec140e0321cb72873441ec222def830a995e115bb170563e68be66",
}


def test_c8000v_tracking_manifest_and_frozen_inputs():
    assert {p.name for p in OUT.iterdir()} == {"readback.txt", "trial-1.json"}
    trial = json.loads((OUT / "trial-1.json").read_bytes())
    previous = json.loads((OUT.parent / "c8000v-flex/trial-1.json").read_bytes())
    for field in (
        "platform",
        "image",
        "image_sha512",
        "release",
        "source",
        "resources",
        "emulator",
    ):
        assert trial[field] == previous[field]
    assert trial["release"] == "17.18.5"
    assert trial["runner_revision"] == "492c449393e8164edc3b8e379206ba4123b105ab"
    assert trial["runner_sha256"] == RECORDED
    assert trial["candidate"] == "lab/c8000v/track.cfg"
    assert replay.SOURCE == BASE / trial["candidate"]
    assert hashlib.sha256(replay.SOURCE.read_bytes()).hexdigest() == RECORDED[trial["candidate"]]
    assert datetime.fromisoformat(trial["started_utc"]) < datetime.fromisoformat(
        trial["finished_utc"]
    )
    assert trial["status"] == "complete" and trial["candidate_lines"] == 13
    for field in (
        "probe_scheduled",
        "peer_tested",
        "forwarding_tested",
        "failover_tested",
        "restart_tested",
        "persistence_tested",
    ):
        assert trial[field] is False


def test_c8000v_independent_command_and_readback_results():
    trial = json.loads((OUT / "trial-1.json").read_bytes())
    assert trial["evidence"] == "readback.txt"
    raw = (OUT / "readback.txt").read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == trial["readback_sha256"]
        == "394ff6432438e6efc17cda4ee390d3f522b43e7bf4ffb5b4a0674e20b13bb259"
    )
    evidence = replay.verify(raw)
    assert evidence["commands"] == trial["command_results"] == ["accepted"] * 13
    assert evidence["readbacks"] == trial["readback_results"] == ["matched"] * 13
    assert replay.matched(evidence) is trial["readback_verified"] is True
    for changed in (raw.replace(b"frequency 10", b"frequency 20"), raw + b"unfiltered\n"):
        with pytest.raises(ConfigError):
            replay.verify(changed)


def test_c8000v_tracking_intent_keeps_operational_review():
    text = replay.SOURCE.read_text(encoding="ascii")
    model = parse("iosxe", text)
    assert not check_references(model)
    rendered = translate("iosxe", model)
    assert normalized(parse("iosxe", rendered)) == normalized(model)
    assert "ip sla schedule" not in rendered
    intent = model[ROOT]
    assert [row["config"]["address"] for row in intent["interfaces"]["interface"]] == [
        ["192.0.2.1/30"],
        ["198.51.100.1/30"],
    ]
    assert intent["active-probes"] == {
        "profile": "iosxe",
        "operation": [
            {
                "id": 101,
                "type": "icmp-echo",
                "target": "192.0.2.2",
                "source-interface": "GigabitEthernet1",
                "frequency": 10,
                "timeout": 1000,
            }
        ],
        "track": [{"id": 101, "operation-id": 101, "mode": "reachability"}],
    }
    assert intent["routing"]["static-route"] == [
        {"prefix": "203.0.113.0/24", "next-hop": "192.0.2.2", "profile": "iosxe", "track": 101},
        {
            "prefix": "203.0.113.0/24",
            "next-hop": "198.51.100.2",
            "profile": "iosxe",
            "distance": 250,
        },
    ]
    result = check_device("iosxe", text)
    assert result.candidate.round_trip and not result.candidate.unresolved
    assert not result.passed_offline_checks and result.readback is None
    assert {
        "probe-target-and-schedule-review-required",
        "static-route-tracking-failover-review-required",
    } <= set(result.candidate.issues)
