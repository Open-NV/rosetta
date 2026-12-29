"""Recheck the saved global IOS XE prefix-limit lines and their exact acceptance boundary."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

from lab.c8000v import replay_tuning as replay
from opennv_rosetta import ROOT, parse, translate

ROOT_DIR = Path(__file__).parents[2]
CAPTURE = ROOT_DIR / "fixtures/captures/iosxe/c8000v-limits"


def test_global_ipv4_limit_observations():
    record = json.loads((CAPTURE / "trial-1.json").read_text())
    raw = (CAPTURE / "readback.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == record["readback_sha256"]
    assert record["release"] == "17.18.5" and record["platform"] == "iosxe"
    assert record["image_sha512"] in (ROOT_DIR / "lab/c8000v/run.sh").read_text()
    assert record["resources"] == {
        "container_memory_gib": 6,
        "cpus": 1,
        "network": "none",
        "host_mounts": False,
    }
    assert record["status"] == "complete"
    assert datetime.fromisoformat(record["started_utc"]) < datetime.fromisoformat(
        record["finished_utc"]
    )
    assert not any(
        record[key]
        for key in [
            "peer_tested",
            "forwarding_tested",
            "persistence_tested",
            "restart_tested",
            "readback_verified",
        ]
    )
    fields = replay.verify(raw, mode="limits")
    assert fields["commands"] == record["command_results"] == ["accepted"] * 20
    assert fields["readbacks"] == record["readback_results"] == ["matched"] * 19 + ["not-present"]
    candidate = (ROOT_DIR / record["candidate"]).read_text()
    assert candidate.splitlines() == replay.LIMITS_EXPECTED
    assert record["candidate_lines"] == len(candidate.splitlines()) == 20
    assert candidate.endswith(" neighbor 192.0.2.19 maximum-prefix 180 75\n")
    # The first capture does not identify the alternative spelling.
    model = parse("iosxe", candidate)
    assert parse("iosxe", translate("iosxe", model)) == model
    peers = {
        n["address"]: n["config"]["peer-controls"]
        for n in model[ROOT]["routing"]["bgp"]["neighbor"]
    }
    assert set(peers) == {f"192.0.2.{i}" for i in range(11, 20)}
    assert peers["192.0.2.19"]["threshold-percent"] == 75
    assert {a for a, conf in peers.items() if conf.get("discard-excess")} == {
        "192.0.2.17",
        "192.0.2.18",
    }


def test_first_runner_at_recorded_revision():
    record = json.loads((CAPTURE / "trial-1.json").read_text())
    assert record["runner_revision"] == "c8dbff1150412a100a80848b9aed2fd3857c4592"
    assert record["runner_sha256"] == {
        "lab/c8000v/Dockerfile": "1331d1f1bd0065556d58019efb50a8c1e9a1533761b35cf203c256a4961bc3b1",
        "lab/c8000v/bgp-limits.cfg": "ec03da03076f1b6f840a1fa23d8bbeb8aa5ac9dae3ef2bbc7fc6e876ec86125e",
        "lab/c8000v/run.sh": "f8cec52d1bea735bc08db39766b6c2b8cb2fbe707db25461fa16e9efa816abd3",
        "lab/c8000v/run-container.sh": "b26bc1c3645d9929a2b261de6bd86168d887429c4c2cf68600096763e48d0e57",
        "lab/c8000v/run-c8000v.exp": "c50dc8658de1cb78ea6a48398225d31bb5980b383ee95869f70833a5986581f2",
        "lab/c8000v/run-c8000v-full-readback.exp": "888cad6570635f1a6e673f390fb298da81f7f6b2bb55e538a65307613ee3b54a",
        "lab/c8000v/run-c8000v-tuning.exp": "9dcba8f740e70120f96bd973855dfb199e7c81cc015f156dfa3ecf75cf2bedab",
        "lab/c8000v/replay_tuning.py": "b99ee910346f11cfd05efedf032e5da4e1d3d29da59499da21d7740417108f8e",
    }
    assert (
        hashlib.sha256((ROOT_DIR / record["candidate"]).read_bytes()).hexdigest()
        == record["runner_sha256"][record["candidate"]]
    )
