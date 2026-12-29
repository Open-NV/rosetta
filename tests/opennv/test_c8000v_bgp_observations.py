"""Recheck the recorded, filtered outcome independently of the simulated console."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lab.c8000v import replay_bgp
from opennv_rosetta import check_device

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "fixtures/captures/iosxe/c8000v-bgp"
FIRST = json.loads((OUT / "trial-1.json").read_text())
TRIAL = json.loads((OUT / "trial-2.json").read_text())


def test_original_baseline_did_not_send_any_bgp_commands():
    assert FIRST["stage"] == "pre-configuration"
    assert FIRST["status"] == "readback-mismatch unexpected-running-config-line"
    assert FIRST["evidence"] == "local-incomplete"
    assert FIRST["candidate_sent"] is FIRST["readback_verified"] is False
    assert "readback_sha256" not in FIRST
    assert FIRST["finished_utc"] <= TRIAL["started_utc"]
    # Original console and replay files from 4d6dc19422915fe304573caf92658c62bd6230c6.
    prior = dict(TRIAL["input_sha256"])
    prior["lab/c8000v/replay_bgp.py"] = (
        "26e846c45e0e81efa5e53bcd344469d9f8a2c5eb0528787f31995b72ef473af5"
    )
    prior["lab/c8000v/run-c8000v-bgp.exp"] = (
        "11429d8a84a656d1b5c2d7aaef2040a646c5f290187f8661f14c5a28598debf6"
    )
    assert FIRST["input_sha256"] == prior
    for key in ("platform", "image_sha512", "release", "source", "resources", "candidate"):
        assert FIRST[key] == TRIAL[key]


def test_bgp_guest_provenance_and_limits():
    same_image = json.loads((OUT.parent / "c8000v-ospfv3/trial-2.json").read_text())
    for key in ("platform", "release", "image", "image_sha512", "source", "emulator", "resources"):
        assert TRIAL[key] == same_image[key]
    assert TRIAL["platform"] == "iosxe" and TRIAL["release"] == "17.18.5"
    start, finish = (
        datetime.strptime(TRIAL[key], "%Y-%m-%dT%H:%M:%SZ")
        for key in ("started_utc", "finished_utc")
    )
    assert start < finish
    assert TRIAL["candidate"] == "lab/c8000v/bgp.cfg"
    assert (
        len((ROOT / TRIAL["candidate"]).read_text().splitlines()) == TRIAL["candidate_lines"] == 10
    )
    assert set(TRIAL["input_sha256"]) == {
        "lab/c8000v/" + name
        for name in (
            "Dockerfile",
            "run.sh",
            "run-container.sh",
            "run-c8000v.exp",
            "run-c8000v-full-readback.exp",
            "run-c8000v-bgp.exp",
            "bgp.cfg",
            "replay_bgp.py",
        )
    }
    # The shared launchers at 3c49cf8 predate the separate tuning mode.
    # Keep their original hashes alongside the live BGP-specific inputs.
    original = {
        "lab/c8000v/Dockerfile": "f36045baf97c14417ff73bf0c83aaf1fd3c1413b54177913c326b62dae2b221e",
        "lab/c8000v/run.sh": "df37f9c33897cad3ef3611fa3155e20f17de999477e6aaab432972939bb80cb8",
        "lab/c8000v/run-container.sh": "9367e5a982fd44363a3584fee6ee802489e5bb628921be911c789430b287cee5",
        "lab/c8000v/run-c8000v.exp": "b9e9e237b92a7f63b05b35d2bcc8835c8d18296082e5e3a3737531db1da430a9",
    }
    for name, digest in TRIAL["input_sha256"].items():
        if name in original:
            assert original[name] == digest
        else:
            assert sha256((ROOT / name).read_bytes()).hexdigest() == digest
    for key in ("peer_tested", "forwarding_tested", "persistence_tested"):
        assert TRIAL[key] is False


def test_bgp_recorded_outcome():
    status = replay_bgp.verify_status((TRIAL["status"] + "\n").encode("ascii"))
    assert status == "complete" and TRIAL["readback_verified"] is True
    assert TRIAL["evidence"] == "local-readback"
    assert {p.name for p in OUT.iterdir()} == {"readback.txt", "trial-1.json", "trial-2.json"}
    raw = (OUT / "readback.txt").read_bytes()
    assert sha256(raw).hexdigest() == TRIAL["readback_sha256"]
    native = replay_bgp.verify(raw)
    assert len(native.splitlines()) == 10
    comparison = check_device("iosxe", (ROOT / TRIAL["candidate"]).read_text(), readback=native)
    assert comparison.comparison in {"identical", "equivalent-model"}
    assert comparison.readback.round_trip and not comparison.passed_offline_checks
    assert set(comparison.readback.issues) == {
        "bgp-default-origination-policy-review-required",
        "bgp-ttl-security-peer-and-path-review-required",
        "bgp-inbound-update-storage-review-required",
    }
