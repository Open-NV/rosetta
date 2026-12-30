"""Pinned and independent checks of the C8000V EoGRE observations."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.c8000v import replay_eogre
from opennv_rosetta import iosxe_eogre

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/iosxe/c8000v-eogre"
REVISION = "d6176a8690ad0c6f4c60f18f03ed5f03f94d3053"
RUNNERS = {
    "Dockerfile",
    "run.sh",
    "run-container.sh",
    "run-c8000v.exp",
    "run-c8000v-te.exp",
    "run-c8000v-eogre.exp",
    "eogre.psv",
    "replay_eogre.py",
}


def selected(trial, digest, revision=REVISION):
    path = CAPTURES / f"trial-{trial}"
    meta = json.loads((path / "provenance.json").read_text())
    assert meta["runner_revision"] == revision
    assert set(meta["runner_sha256"]) == {"lab/c8000v/" + p for p in RUNNERS}
    assert meta["runner_sha256"][meta["candidate"]] == replay_eogre.PLAN
    assert meta["platform"] == "iosxe" and meta["release"] == "17.18.5"
    assert meta["started_utc"] < meta["capture_written_utc"]
    assert meta["resources"] == {
        "cpus": 1,
        "network": "none",
        "container_memory_gib": 6,
        "host_mounts": False,
    }
    assert all(
        meta[k] is False for k in ("forwarding_tested", "managed_tested", "persistence_tested")
    )
    assert meta["exit_code"] == 0 and meta["status"] == "projection-complete"
    raw = (path / "projection.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    assert meta["artifact_sha256"] == {"projection.txt": digest}
    report = replay_eogre.replay(raw)
    assert report == meta["command_results"]

    # Project just the fully matched tunnel lines, in the original plan order.
    # The underlay and partial rows never contribute to this round trip.
    rows = replay_eogre.rows()
    examples = json.loads((ROOT / "fixtures/supplements/iosxe-eogre.json").read_text())["cases"]
    for header in report["matched_tunnels"]:
        assert set(report["by_parent"][header].values()) == {"matched"}
        (expected,) = (c["expected"] for c in examples if c["native"].startswith(header + "\n"))
        text = (
            header + "\n" + "".join(" " + cmd + "\n" for _, parent, cmd in rows if parent == header)
        )
        assert iosxe_eogre.parse(text) == expected
        assert iosxe_eogre.render(expected) == text
    return report


def test_trial_one_preserves_inconsistent_tunnel125():
    directory = CAPTURES / "trial-1"
    report = selected(1, "7228253d5e9704e33ace004bedd3ee88feeb6e5a62742a0ffe7c505b108ef2c9")
    assert report["counts"] == {"matched": 32, "changed": 5}
    assert set(report["matched_tunnels"]) == {
        f"interface Tunnel{i}" for i in (120, 126, 128, 133, 135)
    }
    lines = (directory / "projection.txt").read_text().splitlines()
    assert "t125-mac-address|accepted|1|1" in lines
    assert {row for row in lines if not row.endswith("|accepted|1|1")} == {
        f"t125-{field}|accepted|0|1" for field in ("ip", "source", "mode", "key", "vlan")
    }


def test_trial_two_stopped_before_the_plan():
    path = CAPTURES / "trial-2"
    meta = json.loads((path / "provenance.json").read_text())
    assert meta["runner_revision"] == REVISION
    assert (
        meta["runner_sha256"]
        == json.loads((CAPTURES / "trial-1/provenance.json").read_text())["runner_sha256"]
    )
    assert meta["status"] == "incomplete" and meta["exit_code"] == 1
    assert meta["fixed_plan_commands_sent"] == 0
    assert set(p.name for p in path.iterdir()) == {"stage.txt", "provenance.json"}
    stage = (path / "stage.txt").read_bytes()
    assert stage == b"C8000V stage: EoGRE baseline malformed readback\n"
    assert meta["artifact_sha256"] == {"stage.txt": hashlib.sha256(stage).hexdigest()}


@pytest.mark.parametrize(
    "trial, revision",
    [
        (3, "95890ac153be9f27f00f1e0d8b58c879c4f9fd8f"),
        (4, "009ecadbcc78da6c0b3f3fb7b772726035a42a2f"),
    ],
)
def test_serial_preamble_failures_retain_their_own_runner(trial, revision):
    path = CAPTURES / f"trial-{trial}"
    meta = json.loads((path / "provenance.json").read_text())
    assert meta["runner_revision"] == revision
    assert meta["runner_sha256"][meta["candidate"]] == replay_eogre.PLAN
    assert meta["status"] == "incomplete" and meta["exit_code"] == 1
    assert meta["fixed_plan_commands_sent"] == 0
    assert set(p.name for p in path.iterdir()) == {"stage.txt", "provenance.json"}
    stage = (path / "stage.txt").read_bytes()
    assert stage == b"C8000V stage: EoGRE unexpected preamble\n"
    assert meta["artifact_sha256"] == {"stage.txt": hashlib.sha256(stage).hexdigest()}


def test_trial_five_prompt_success_does_not_imply_a_readback():
    path = CAPTURES / "trial-5"
    meta = json.loads((path / "provenance.json").read_text())
    assert meta["runner_revision"] == "456f29ac6314b91cbe7e6f355079263e22a893dd"
    assert meta["runner_sha256"][meta["candidate"]] == replay_eogre.PLAN
    assert meta["status"] == "incomplete" and meta["exit_code"] == 1
    assert meta["fixed_plan_commands_sent"] == meta["interface_prompts"] == 37
    assert meta["discarded_parent_frames"] == 3 and meta["initial_settle_lines"] == 104
    assert set(p.name for p in path.iterdir()) == {"stage.txt", "provenance.json"}
    stage = (path / "stage.txt").read_bytes()
    assert stage == b"C8000V stage: EoGRE first no complete frame\n"
    assert meta["artifact_sha256"] == {"stage.txt": hashlib.sha256(stage).hexdigest()}


def test_trial_six_has_two_complete_readbacks():
    report = selected(
        6,
        "77b2aaf035065ae3d47c80be996fd3af3c379a6aafb7ba6e933b2d07ead017d5",
        "339518a08941b333c8f73b020cce46e8dd263de1",
    )
    assert report["counts"] == {"matched": 37}
    assert set(report["matched_tunnels"]) == {
        f"interface Tunnel{i}" for i in (120, 125, 126, 128, 133, 135)
    }
    assert len(report["by_parent"]) == 9
    assert len(report["by_parent"]["interface Tunnel125"]) == 6
    assert all(
        line.endswith("|accepted|1|1")
        for line in (CAPTURES / "trial-6/projection.txt").read_text().splitlines()
    )
