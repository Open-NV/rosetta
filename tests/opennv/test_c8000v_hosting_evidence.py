"""The real XE hosting trial remains distinct from simulated console cases."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.c8000v import replay_tuning as replay
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
OUT = BASE / "fixtures/captures/iosxe/c8000v-hosting"


def test_hosting_evidence_is_scoped_to_commands_only():
    assert {p.name for p in OUT.iterdir()} == {"readback.txt", "trial-1.json", "trial-2.json"}
    trial = json.loads((OUT / "trial-2.json").read_bytes())
    original = json.loads((OUT.parent / "c8000v-flex/trial-1.json").read_bytes())
    for field in (
        "platform",
        "image",
        "image_sha512",
        "release",
        "source",
        "resources",
        "emulator",
    ):
        assert trial[field] == original[field]
    assert trial["release"] == "17.18.5"
    assert datetime.fromisoformat(trial["started_utc"]) < datetime.fromisoformat(
        trial["finished_utc"]
    )
    assert trial["status"] == "complete"
    assert trial["candidate"] == "lab/c8000v/hosting.cfg"
    assert trial["candidate_lines"] == 2
    assert not any(
        trial[k]
        for k in (
            "guest_application_installed",
            "guest_application_started",
            "iox_enable_command_sent",
            "forwarding_tested",
            "peer_tested",
            "persistence_tested",
            "restart_tested",
        )
    )
    assert set(trial["runner_sha256"]) == {
        "lab/c8000v/" + n
        for n in (
            "run.sh",
            "run-container.sh",
            "Dockerfile",
            "run-c8000v.exp",
            "run-c8000v-tuning.exp",
            "run-c8000v-full-readback.exp",
            "hosting.cfg",
            "replay_tuning.py",
        )
    }
    # These files are recorded as the exact sources for the immutable trial;
    # the live launcher now includes the separate track campaign.
    historical = {
        "lab/c8000v/Dockerfile": "a302c4fac4284e100b7b349e1a3c6a5be0f64c577454ba9cc5cd1f08c5220040",
        "lab/c8000v/run.sh": "96ccf9c1f71bdb34c116c4b9e433519706062a8c408d9fe64300033d50372091",
        "lab/c8000v/run-container.sh": "29ace52c6961935a8545f7cafef1f9a2d5060f7dddb6068407f4ed2239a2b27a",
        "lab/c8000v/run-c8000v.exp": "5a2d4b14f7f5dcbfab75fe9f1c17e034536d95357b70a41cd0565c5f17453d4d",
        "lab/c8000v/replay_tuning.py": "1687758aef4cc76f899730d5f1107c5e0f3361416aef5357672ecf87970d1806",
        "lab/c8000v/run-c8000v-tuning.exp": "6da0fb49aa020f9bfef2ade395601f3d0e81feb6823740b96e2f2e9be5694454",
    }
    for name, digest in trial["runner_sha256"].items():
        if name in historical:
            assert digest == historical[name]
        else:
            assert hashlib.sha256((BASE / name).read_bytes()).hexdigest() == digest
    raw = (OUT / "readback.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == trial["readback_sha256"]
    results = replay.verify(raw, mode="hosting")
    assert (
        results["commands"]
        == trial["command_results"]
        == ["unconfirmed-global", "skipped-parent-unconfirmed"]
    )
    assert results["readbacks"] == trial["readback_results"] == ["unavailable", "unavailable"]
    assert trial["evidence"] == "local-incomplete" and trial["readback_verified"] is False
    text = (BASE / trial["candidate"]).read_text()
    cases = json.loads((BASE / "fixtures/typed/iosxe.json").read_bytes())
    case = next(v for v in cases if v["id"] == "hostapp-management")
    assert trial["vector_id"] == case["id"]
    assert text == case["native"].rstrip() + "\n"
    model = parse("iosxe", text)
    assert model == case["expected"] == parse("iosxe", translate("iosxe", model))
    assert [r.code for r in check_references(model)] == ["iosxe-hosting-iox-service"]
    assert not check_device("iosxe", text).passed_offline_checks
    for mode in ("tuning", "flex"):
        with pytest.raises(ConfigError):
            replay.verify(raw, mode=mode)


def test_first_trial_is_a_preserved_timeout_with_no_device_verdict():
    trial = json.loads((OUT / "trial-1.json").read_bytes())
    second = json.loads((OUT / "trial-2.json").read_bytes())
    for field in (
        "platform",
        "image",
        "image_sha512",
        "release",
        "source",
        "resources",
        "emulator",
        "candidate",
        "vector_id",
        "baseline",
        "candidate_lines",
    ):
        assert trial[field] == second[field]
    assert (
        datetime.fromisoformat(trial["started_utc"])
        < datetime.fromisoformat(trial["finished_utc"])
        < datetime.fromisoformat(second["started_utc"])
    )
    assert trial["status"] == "command-timeout"
    assert trial["status_sha256"] == hashlib.sha256(b"command-timeout\n").hexdigest()
    assert trial["evidence"] == "local-incomplete"
    assert trial["command_results"] == ["unconfirmed", "not-sent"]
    assert trial["readback_results"] == ["unavailable"] * 2
    assert "readback_sha256" not in trial
    assert not any(
        trial[k]
        for k in (
            "readback_verified",
            "guest_application_installed",
            "guest_application_started",
            "iox_enable_command_sent",
            "forwarding_tested",
            "peer_tested",
            "persistence_tested",
            "restart_tested",
        )
    )
    # The retry changed the prompt handling, status collection and replay.
    assert trial["runner_sha256"] == {
        "lab/c8000v/Dockerfile": "a302c4fac4284e100b7b349e1a3c6a5be0f64c577454ba9cc5cd1f08c5220040",
        "lab/c8000v/run.sh": "27e8f8a8d3839c5cfd17ce36d05ee3c4e60b2ec82fbd1bfdff8969acdeaf831e",
        "lab/c8000v/run-container.sh": "29ace52c6961935a8545f7cafef1f9a2d5060f7dddb6068407f4ed2239a2b27a",
        "lab/c8000v/replay_tuning.py": "45818c15ebc7dd228c9a23586a7e37f17510d8ca61a3b962cb3a6a02163b071a",
        "lab/c8000v/run-c8000v.exp": "5a2d4b14f7f5dcbfab75fe9f1c17e034536d95357b70a41cd0565c5f17453d4d",
        "lab/c8000v/run-c8000v-full-readback.exp": "888cad6570635f1a6e673f390fb298da81f7f6b2bb55e538a65307613ee3b54a",
        "lab/c8000v/run-c8000v-tuning.exp": "eb1ba85b5fd04974a08767b32a8511ba969a5b16f4ac04896901a9b173619d9c",
        "lab/c8000v/hosting.cfg": "c32314b0dbaadedaa3627f43b3ab1f5182fdbfb49545df152f44f7fc29f40b6e",
    }
