"""Pinned real image results and lossy projections for the Ethernet handoff."""

import csv
import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import pytest

from lab.c8000v import handoff_report, replay_handoff
from opennv_rosetta import check_device

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "fixtures/captures/iosxe/c8000v-handoff"
FILES = {
    "Dockerfile",
    "run.sh",
    "run-container.sh",
    "run-c8000v.exp",
    "run-c8000v-te.exp",
    "run-c8000v-eogre.exp",
    "run-c8000v-handoff.exp",
    "replay_handoff.py",
    "handoff.psv",
}


def read_trial(number, revision, manifest_digest, projection_digest, selected_digest):
    directory = BASE / f"trial-{number}"
    meta = (directory / "provenance.json").read_bytes()
    assert sha256(meta).hexdigest() == manifest_digest
    details = json.loads(meta)
    assert details["status"] == "projection-complete" and details["exit_code"] == 0
    assert details["runner_revision"] == revision
    assert set(details["runner_sha256"]) == {"lab/c8000v/" + name for name in FILES}
    assert details["runner_sha256"][details["candidate"]] == replay_handoff.PLAN
    assert details["platform"] == "iosxe" and details["release"] == "17.18.5"
    assert details["resources"] == {
        "cpus": 1,
        "container_memory_gib": 6,
        "network": "none",
        "host_mounts": False,
    }
    assert all(
        details[k] is False
        for k in ("managed_tested", "persistence_tested", "forwarding_tested", "peer_tested")
    )
    assert datetime.fromisoformat(details["started_utc"]) < datetime.fromisoformat(
        details["finished_utc"]
    )
    raw = (directory / "projection.txt").read_bytes()
    assert sha256(raw).hexdigest() == projection_digest
    assert details["artifact_sha256"] == {"projection.txt": projection_digest}
    projected = replay_handoff.replay(raw)
    assert projected == details["command_results"]
    assert details["selected_lines"]["baseline"]["lines_including_anchors"] == 3
    assert all(record.split(b"|")[2] == b"0" for record in raw.splitlines())
    selected = handoff_report.selected_config(raw)
    assert selected.encode() == (directory / "selected.cfg").read_bytes()
    assert sha256(selected.encode()).hexdigest() == selected_digest
    assert check_device("iosxe", selected).candidate.round_trip
    return projected


def test_initial_projection():
    results = read_trial(
        1,
        "c24f0fa26b6b3e040f773b60a19b36c7a34f1a71",
        "93107b938a21700ed1e5516ec16647eb0e9bc80c32a57d3c3360f73d5070da0d",
        "96ef140ecc4fb4200518e945a1e3986fcd652431edc175e921de3afd6bb6802a",
        "2b729a5cfb751639c268f2da24ed3666426232dfc97b2092a04862b1232f046f",
    )
    assert results["counts"] == {"matched": 29, "changed": 12, "not-observed": 11, "rejected": 2}
    assert {k for k, v in results["by_id"].items() if v == "rejected"} == {
        "multicast",
        "link-state",
    }
    assert results["by_id"]["ospf-spf"] == "matched"
    assert results["by_id"]["pbr-binding"] == "changed"
    assert results["by_id"]["hub-map"] == "not-observed"


def test_selected_configuration_never_fills_in_unknown_values():
    payload = (BASE / "trial-1/projection.txt").read_bytes()
    text = handoff_report.selected_config(payload)
    assert "timers throttle spf 50 200 5000" in text
    for command in (
        "ip nhrp map multicast dynamic",
        "ip policy route-map RELAY",
        "distribute link-state",
        "ip multicast-routing",
        "redistribute static subnets",
    ):
        assert command not in text
    assert "no ip nhrp" not in text
    bad = payload.replace(b"|accepted|0|1|1", b"|error|0|0|1", 1)
    with pytest.raises(ValueError):
        handoff_report.selected_config(bad)
    with pytest.raises(ValueError):
        handoff_report.compare(payload, bad)


def test_second_projection():
    results = read_trial(
        2,
        "b5ebf91a82e9bd084019ab2430d5f1a50e5b8786",
        "5561ac85a7306454d96fa941925e737291738868906feed4da7f64063bd8a17c",
        "ab486d442d8cc4230bbf62368d81c7eef686f1b0a19f86295c838b76261219bf",
        "5087022abcbb0ec6e291e5a61e4eae79f0b6c8feca2d66ef3e81c60f1078d9cd",
    )
    assert results["counts"] == {"matched": 36, "changed": 6, "not-observed": 10, "rejected": 2}
    assert {k for k, v in results["by_id"].items() if v == "rejected"} == {
        "multicast",
        "link-state",
    }
    report = check_device("iosxe", (BASE / "trial-2/selected.cfg").read_text())
    assert not report.passed_offline_checks
    assert [issue.code for issue in report.candidate.unresolved] == ["pbr-route-map"]
    assert results["by_id"]["pbr-binding"] == "matched"
    assert results["by_id"]["pbr-match"] == results["by_id"]["pbr-next"] == "changed"


def test_independent_trials_and_comparison():
    first, second = [json.loads((BASE / f"trial-{n}/provenance.json").read_bytes()) for n in (1, 2)]
    for field in ("candidate", "image_sha512", "release", "image", "emulator", "resources"):
        assert first[field] == second[field]
    assert first["runner_revision"] != second["runner_revision"]
    assert datetime.fromisoformat(first["finished_utc"]) < datetime.fromisoformat(
        second["started_utc"]
    )
    projections = [(BASE / f"trial-{n}/projection.txt").read_bytes() for n in (1, 2)]
    comparison = handoff_report.compare(*projections)
    assert comparison == json.loads((BASE / "comparison.json").read_bytes())
    assert {k: len(v) for k, v in comparison.items()} == {
        "matched_in_both": 29,
        "same_other_result": 17,
        "different_results": 8,
    }
    assert set(comparison["matched_in_both"]) == {
        key
        for key, outcome in first["command_results"]["by_id"].items()
        if outcome == second["command_results"]["by_id"][key] == "matched"
    }


def test_evidence_cannot_credit_a_changed_or_missing_setting():
    catalog = json.loads((BASE / "settings.json").read_bytes())
    assert catalog["plan_sha256"] == replay_handoff.PLAN
    groups = {row["feature"]: row["selectors"] for row in catalog["groups"]}
    assert len(groups) == len(catalog["groups"]) == 33
    assert sorted(key for keys in groups.values() for key in keys) == sorted(
        key for key, *_ in replay_handoff.rows()
    )
    with (ROOT / "inventory/virtual-evidence.psv").open() as stream:
        ledger = list(csv.DictReader(stream, delimiter="|"))
    for n in (1, 2):
        meta = BASE / f"trial-{n}/provenance.json"
        outcomes = json.loads(meta.read_bytes())["command_results"]["by_id"]
        source = "../" + meta.relative_to(ROOT).as_posix()
        attached = [line for line in ledger if line["source"] == source]
        assert {r["feature"] for r in attached} == groups.keys()
        for feature, keys in groups.items():
            lines = [r for r in attached if r["feature"] == feature]
            assert all(r["platform"] == "iosxe" for r in lines)
            for key in keys:
                matching = [r for r in lines if key in r["scope"].split(".")[0].split()]
                assert len(matching) == 1
                grade = {
                    "matched": "local-readback",
                    "changed": "local-mismatch",
                    "not-observed": "local-mismatch",
                    "rejected": "local-rejection",
                    "error": "local-rejection",
                    "parent-rejected": "local-rejection",
                    "parent-error": "local-rejection",
                }[outcomes[key]]
                assert matching[0]["evidence"] == grade
                assert matching[0]["scope"].startswith(
                    {
                        "matched": "After a clean baseline both reads matched",
                        "changed": "Only one read included",
                        "not-observed": "Neither read contained the expected spelling for",
                    }.get(outcomes[key], "The CLI rejected")
                )
