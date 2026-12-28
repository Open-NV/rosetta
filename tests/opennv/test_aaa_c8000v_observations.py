"""Reproduce observed C8000V endpoint checks, including incomplete probes."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

from lab.c8000v import replay_aaa

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "fixtures/captures/iosxe/c8000v-aaa"
TRIAL1 = json.loads((BASE / "trial-1.json").read_text())
TRIAL2 = json.loads((BASE / "trial-2.json").read_text())


def test_provenance_and_isolation():
    # The initial console reader failed before configuration. Its old digest is
    # part of the historical record even after the framing fix.
    reader = "lab/c8000v/run-c8000v-aaa.exp"
    assert (
        TRIAL1["input_sha256"][reader]
        == "4e3f367e5820a5bca872895b35436b10a564db7350ef1ca4a5dbca3dd285ac4e"
    )
    wrapper = "lab/c8000v/run-container.sh"
    assert (
        TRIAL1["input_sha256"][wrapper]
        == "dbb4a71de37c59903c4327c4b243b1a101630be37cab7bc88035e7a969e1621c"
    )
    assert TRIAL1["status"] == "runner-failed"
    assert TRIAL1["stage"] == "preflight-control-character"
    assert TRIAL1["evidence"] == "local-incomplete"
    assert not TRIAL1["readback_verified"] and TRIAL1["commands_sent"] == 0
    assert "readback_sha256" not in TRIAL1
    assert TRIAL2["input_sha256"][reader] != TRIAL1["input_sha256"][reader]
    assert TRIAL1["input_sha256"].keys() == TRIAL2["input_sha256"].keys()
    assert TRIAL1["release"] == TRIAL2["release"] == "17.18.5"
    assert TRIAL1["platform"] == TRIAL2["platform"] == "iosxe"
    assert TRIAL1["image_sha512"] == TRIAL2["image_sha512"]
    assert TRIAL1["image"] == TRIAL2["image"]
    assert datetime.fromisoformat(TRIAL1["finished_utc"]) < datetime.fromisoformat(
        TRIAL2["started_utc"]
    )
    for trial in (TRIAL1, TRIAL2):
        assert trial["console_steps"] == len(replay_aaa.COMMANDS) == 26
        assert trial["candidate_lines"] == len(replay_aaa.EXPECTED) == 20
        assert trial["candidate"] == "lab/c8000v/aaa.cfg"
        assert trial["input_sha256"][trial["candidate"]] == replay_aaa.PLAN
        assert trial["resources"] == {
            "network": "none",
            "cpus": 1,
            "container_memory_gib": 6,
            "host_mounts": False,
        }
        assert not any(
            trial[k]
            for k in (
                "peer_tested",
                "authentication_tested",
                "forwarding_tested",
                "persistence_tested",
            )
        )
        assert datetime.fromisoformat(trial["started_utc"]) < datetime.fromisoformat(
            trial["finished_utc"]
        )
        assert (
            trial["input_sha256"]["lab/c8000v/Dockerfile"]
            == "2ca0cccdd83b2c472a76541cc620eb073cccab6e709a45bf1926235dc041cb79"
        )
        assert (
            trial["input_sha256"]["lab/c8000v/run.sh"]
            == "12e1ee689a8f7dffb1573e231a7abd25aeb3da22aa790a81536556ea042fddc8"
        )
        assert (
            trial["input_sha256"]["lab/c8000v/run-c8000v.exp"]
            == "e9d067e3f89ccfd93a199eba81c4a376efe64dc3b54a5fd85e1a704dcba73e42"
        )
    assert (
        TRIAL2["input_sha256"][reader]
        == "880476c3c7ba080655238cbb35b2d39bdbe2d65da306ee03f465d850857005ed"
    )
    assert (
        TRIAL2["input_sha256"][wrapper]
        == "a3e2675c297966636af8a4cbf52b89492105e5af2d1cc0835762291cf93d1b10"
    )


def test_declarations_rejected_without_sending_aaa_new_model():
    assert (
        replay_aaa.verify_status((BASE / "status.txt").read_bytes())
        == TRIAL2["status"]
        == "endpoint-readback-partial"
    )
    raw = (BASE / "readback.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == TRIAL2["readback_sha256"]
    assert (
        replay_aaa.verify(raw) == "endpoint-readback-partial matched-0-of-14 rejected-6 unmodeled-0"
    )
    assert TRIAL2["evidence"] == "local-rejection"
    assert TRIAL2["commands_sent"] == TRIAL2["rejected"] == 6
    assert TRIAL2["accepted"] == TRIAL2["matched"] == 0 and TRIAL2["skipped"] == 20
    assert not TRIAL2["readback_verified"]
    lines = raw.decode("ascii").splitlines()
    for index in range(1, 27):
        result = (
            "rejected-invalid-input"
            if index in (1, 7, 13, 16, 19, 23)
            else "skipped-parent-rejected"
        )
        assert lines[index + 3] == f"command-{index:02d} {result}"
    assert lines[30:] == [f"match-{i:02d} 0" for i in range(1, 21)]


def test_global_model_is_never_inferred_from_endpoint_intent():
    from opennv_rosetta import check_device, parse, translate

    endpoints = (ROOT / TRIAL2["candidate"]).read_text()
    prerequisite = (ROOT / "lab/c8000v/aaa-new-model.cfg").read_text()
    assert prerequisite == "aaa new-model\n"
    for include in (False, True):
        source = (prerequisite if include else "") + endpoints
        model = parse("iosxe", source)
        rendered = translate("iosxe", model)
        assert ("aaa new-model" in rendered.splitlines()) is include
        assert parse("iosxe", rendered) == model
        issues = check_device("iosxe", source).candidate.issues
        assert ("iosxe-aaa-new-model-prerequisite-unverified" in issues) is not include
        assert ("aaa-access-review-required" in issues) is include
        assert "aaa-external-credentials-review-required" in issues


def test_model_trial_archived_plan_and_immutable_prerequisite():
    trial = json.loads((BASE / "trial-3.json").read_text())
    assert (
        datetime.fromisoformat(TRIAL2["finished_utc"])
        < datetime.fromisoformat(trial["started_utc"])
        < datetime.fromisoformat(trial["finished_utc"])
    )
    for key in (
        "platform",
        "image",
        "image_sha512",
        "release",
        "resources",
        "emulator",
        "candidate",
        "console_steps",
        "candidate_lines",
    ):
        assert trial[key] == TRIAL2[key]
    assert not any(
        trial[k]
        for k in ("peer_tested", "authentication_tested", "forwarding_tested", "persistence_tested")
    )
    assert trial["prerequisite"] == "lab/c8000v/aaa-new-model.cfg"
    assert trial["prerequisite_verified"] is True
    assert set(trial["input_sha256"]) == set(TRIAL2["input_sha256"]) | {
        trial["prerequisite"],
        "lab/c8000v/replay_aaa.py",
    }
    # Shared launchers gained a separate NAT64 mode after the AAA collection.
    # Their original bytes remain available in Open-NV/rosetta at 7323d4dbdfc4.
    archived = {
        "lab/c8000v/Dockerfile": "b1c70cd0fb1084003b153381799bf43dae2fceaa278fd99a1a50317952e12303",
        "lab/c8000v/run.sh": "7a92de6cbd1128f68c8a6cd4e3a4db38b65c1284e0b7e6580eaf30817f20ec13",
        "lab/c8000v/run-container.sh": "a3e2675c297966636af8a4cbf52b89492105e5af2d1cc0835762291cf93d1b10",
        "lab/c8000v/run-c8000v.exp": "e9d067e3f89ccfd93a199eba81c4a376efe64dc3b54a5fd85e1a704dcba73e42",
    }
    for name, digest in trial["input_sha256"].items():
        if name in archived:
            assert digest == archived[name]
            continue
        data = (ROOT / name).read_bytes()
        if name == "lab/c8000v/run-c8000v-aaa.exp":
            # The launcher at collection time had an extra blank line at EOF.
            data += b"\n"
        assert hashlib.sha256(data).hexdigest() == digest
    assert trial["input_sha256"][trial["candidate"]] == replay_aaa.PLAN
    assert trial["input_sha256"][trial["prerequisite"]] == replay_aaa.MODEL_PLAN
    assert (
        replay_aaa.verify_status((BASE / "model-status.txt").read_bytes())
        == trial["status"]
        == "complete"
    )
    assert trial["evidence"] == "local-readback"
    assert trial["readback_verified"] is True


def test_observed_endpoints_with_explicit_model():
    trial = json.loads((BASE / "trial-3.json").read_text())
    raw = (BASE / "model-readback.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == trial["readback_sha256"]
    assert (
        replay_aaa.verify(raw, model=True)
        == "endpoint-readback-complete groups-complete matched-20-of-20 rejected-0 unmodeled-0"
    )
    lines = raw.decode("ascii").splitlines()
    assert [line.split(" ")[1] for line in lines[5:31]] == ["accepted"] * 26
    assert trial["commands_sent"] == 26
    assert trial["accepted"] == 26 and trial["rejected"] == 0 and trial["skipped"] == 0
    bits = "".join(line[-1] for line in lines[31:])
    assert bits[:5] == "11111" and bits[5:10] == "11111"
    assert bits[10:12] == "11" and bits[12:14] == "11"
    assert bits[14:17] == "111" and bits[17:] == "111"
    assert bits.count("1") == trial["matched"] == 20
