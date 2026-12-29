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


def test_earlier_accepted_commands_without_neighbor_readback_remain_unresolved():
    import pytest

    from lab.c8000v.limit_projection import project
    from opennv_rosetta import ConfigError

    path = CAPTURE.with_name("c8000v-limitdefaults")
    record = json.loads((path / "trial-1.json").read_text())
    raw = (path / "readback.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == record["readback_sha256"]
    fields = replay.verify(raw, mode="limitdefaults")
    assert fields["commands"] == record["command_results"] == ["accepted"] * 12
    assert (
        fields["readbacks"] == record["readback_results"] == ["matched"] * 2 + ["not-present"] * 10
    )
    assert record["runner_revision"] == "077bd7caf9bed177de69e3bc5f0000787b3f5790"
    assert record["readback_verified"] is False
    historical = {
        "lab/c8000v/Dockerfile": "dbdf87f5af469ec495429cffd26f40bf16116956473884cb5319ff4a08bd5be5",
        "lab/c8000v/run.sh": "a0a8cb299057b741477cdfe1d9e1b4991272ca6b4ee82559fbcba9c2b2f9662c",
        "lab/c8000v/run-container.sh": "2ff60eec944e362749f1974bbc2e6fa2475e90442e47fee4b70776dd43da4e11",
        "lab/c8000v/run-c8000v.exp": "6de84bcc82a96ec3aef8596307a3403a70d4c0e789fda4b3085bb52eb4559c61",
        "lab/c8000v/run-c8000v-tuning.exp": "e4d2774899bbfa6d6a2f17be73a7114f63c1df00f61a2914d6747afdb22765c7",
    }
    assert len(record["runner_sha256"]) == 8
    for name, sha in record["runner_sha256"].items():
        assert sha == historical.get(
            name, hashlib.sha256((ROOT_DIR / name).read_bytes()).hexdigest()
        )
    with pytest.raises(ConfigError):
        project(raw)


DEFAULT_SPELLINGS = [
    "matched",
    "matched",
    "matched",
    "implicit-default",
    "matched",
    "implicit-default",
    "matched",
    "implicit-default",
    "matched",
    "alternate-threshold",
    "matched",
    "implicit-default",
]
CONTROLS = CAPTURE.with_name("c8000v-limitdefaults")


# SHA-256 of the files in the recorded commits before largecomm was added.
SCAN_RUNNERS = {
    "lab/c8000v/Dockerfile": "dbdf87f5af469ec495429cffd26f40bf16116956473884cb5319ff4a08bd5be5",
    "lab/c8000v/run.sh": "a3eaa6f71e989908cea983f20347fd8e55dd4f6c74fb9ee83b3a2a21f2763a49",
    "lab/c8000v/run-container.sh": "2ff60eec944e362749f1974bbc2e6fa2475e90442e47fee4b70776dd43da4e11",
    "lab/c8000v/run-c8000v.exp": "6de84bcc82a96ec3aef8596307a3403a70d4c0e789fda4b3085bb52eb4559c61",
}


def _scans(index, revision, old_runner=None, *, delay=30):
    first = json.loads((CAPTURE / "trial-1.json").read_text())
    before = json.loads((CONTROLS / f"trial-{index - 1}.json").read_text())
    trial = json.loads((CONTROLS / f"trial-{index}.json").read_text())
    assert first["release"] == trial["release"] == "17.18.5"
    assert first["image_sha512"] == trial["image_sha512"]
    assert first["resources"] == trial["resources"]
    assert (
        datetime.fromisoformat(before["finished_utc"])
        < datetime.fromisoformat(trial["started_utc"])
        < datetime.fromisoformat(trial["finished_utc"])
    )
    assert trial["delay_seconds"] == delay and trial["status"] == "complete"
    assert trial["runner_revision"] == revision
    assert trial["candidate"] == "lab/c8000v/bgp-limitdefaults.cfg"
    assert trial["candidate_lines"] == 12
    assert len(trial["runner_sha256"]) == 8
    for name, digest in trial["runner_sha256"].items():
        if old_runner and name == "lab/c8000v/run-c8000v-tuning.exp":
            assert old_runner == digest
        elif name in SCAN_RUNNERS:
            assert digest == SCAN_RUNNERS[name]
        else:
            assert hashlib.sha256((ROOT_DIR / name).read_bytes()).hexdigest() == digest
    for field in ["peer_tested", "forwarding_tested", "persistence_tested", "restart_tested"]:
        assert trial[field] is False
    buffers = []
    for phase in ("initial", "readback"):
        raw = (CONTROLS / f"{phase}-{index}.txt").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == trial[f"{phase}_sha256"]
        result = replay.verify(raw, mode="limitdefaults")
        assert result["commands"] == trial["command_results"] == ["accepted"] * 12
        assert result["readbacks"] == trial[f"{phase}_results"]
        buffers.append(raw)
    return trial, *buffers


def _compare_default_form(trial, observed, filename, field_prefix=""):
    from opennv_rosetta import check_device

    assert (CONTROLS / filename).read_bytes() == observed.encode("ascii")
    assert (
        hashlib.sha256(observed.encode()).hexdigest() == trial[field_prefix + "projection_sha256"]
    )
    candidate = (ROOT_DIR / trial["candidate"]).read_text()
    assert candidate.splitlines() == replay.LIMITDEFAULTS_EXPECTED
    assert trial[field_prefix + "exact_input_match"] is False
    differences = [
        i
        for i, (a, b) in enumerate(
            zip(candidate.splitlines(), observed.splitlines(), strict=True), 1
        )
        if a != b
    ]
    assert trial[field_prefix + "different_input_lines"] == differences == [4, 8, 12]
    assert (
        check_device("iosxe", candidate, readback=observed).comparison
        == trial[field_prefix + "comparison"]
        == "different"
    )
    model = parse("iosxe", observed)
    assert parse("iosxe", translate("iosxe", model)) == model
    peers = {
        p["address"]: p["config"]["peer-controls"]
        for p in model[ROOT]["routing"]["bgp"]["neighbor"]
    }
    assert peers["192.0.2.19"] == peers["192.0.2.20"] == {"profile": "iosxe", "maximum-prefix": 180}
    assert peers["192.0.2.21"] == {"profile": "iosxe", "maximum-prefix": 190, "warning-only": True}
    assert peers["192.0.2.22"] == {
        "profile": "iosxe",
        "maximum-prefix": 200,
        "threshold-percent": 85,
        "restart-minutes": 7,
    }
    assert peers["192.0.2.23"] == {
        "profile": "iosxe",
        "maximum-prefix": 210,
        "discard-excess": True,
    }


def test_the_first_complete_threshold_scan_survives_an_unframed_second_query():
    import pytest

    from lab.c8000v.limit_projection import project
    from opennv_rosetta import ConfigError

    record, early, final = _scans(
        2,
        "ee3ab0008f73a9a38de974290387fbe718cde016",
        "3d645e34c5fd423ad68f39b71a2c42f52279b529b159da42bf19481b30371158",
    )
    assert record["initial_results"] == DEFAULT_SPELLINGS
    assert record["readback_results"] == ["unavailable"] * 12
    assert not record["readback_verified"]
    assert "projection_sha256" not in record
    with pytest.raises(ConfigError):
        project(final, initial=early)
    _compare_default_form(record, project(early), "initial-projection-2.cfg", "initial_")


def test_rejected_first_scan_prevents_a_second_query_and_cannot_be_counted_twice():
    import pytest

    from lab.c8000v.limit_projection import project
    from opennv_rosetta import ConfigError

    record, early, final = _scans(
        3,
        "e7f6ddc6d62b6b68bfe004edc467c2d1cb565d72",
        "55983957ecb6965f58654e08a3067d811a25afcd11c69e62ed58b0fcec87ac17",
        delay=0,
    )
    assert record["initial_results"] == record["readback_results"] == ["unavailable"] * 12
    assert not record["readback_verified"]
    assert record["delayed_scan_attempted"] is False
    assert record["reason"] == "initial-framing-rejected"
    assert early == final
    assert not any("projection" in name for name in record)
    with pytest.raises(ConfigError):
        project(final, initial=early)
    with pytest.raises(ConfigError):
        project(early)
