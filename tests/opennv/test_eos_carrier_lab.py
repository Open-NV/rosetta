"""Frozen EOS carrier/QinQ captures, manifest allowlists and frame worker evidence."""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import pytest

from lab.eos.qinq.frames import CASES, PACKET_AUXDATA, SOL_PACKET, restore
from lab.eos.qinq.invoke import complete
from opennv_rosetta import parse, translate

ROOT = Path(__file__).parents[2]
CAPTURE_DIR = ROOT / "fixtures/captures/eos"
MANIFEST_DIR = ROOT / "lab/eos/campaign"
CAPTURE_HASHES = {
    "carrier/trial-1.json": "54aaca8d15dcfcbafc79c4bad08dbf5ba8158d04ec0d889af753408bde632ece",
    "carrier/trial-2.json": "29935767fe3f74c550039731280f9c60d7393845076d63aa29294110eb49348f",
    "carrier/trial-3.json": "5208962c92418f35d52b9db36e5e51fea95d29964cde7cf3b2400dcccf040273",
    "carrier/trial-4.json": "ad20fb630132ab4799e8704a7006bd750d1a88c20ee24dfdf0fe1e01294620b8",
    "qinq/trial-1.json": "22ca807827fe78f0e9923d47c0256bc4b5a2229274da450a01dedebbd6106cbf",
}


def load_json(path: Path):
    return json.loads(path.read_text())


def capture(key):
    return load_json(CAPTURE_DIR / key)


def manifest(case_set_id):
    if case_set_id == "eos-qinq-v1":
        name = "qinq-v1.json"
    else:
        name = f"carrier-v{case_set_id.rsplit('v', 1)[1]}.json"
    return load_json(MANIFEST_DIR / name)


@pytest.mark.parametrize("key", tuple(CAPTURE_HASHES))
def test_capture_digest_and_privacy_allowlist_are_frozen(key):
    path = CAPTURE_DIR / key
    assert hashlib.sha256(path.read_bytes()).hexdigest() == CAPTURE_HASHES[key]
    doc = load_json(path)
    allowed = {
        "container_name",
        "network_mode",
        "case_set_id",
        "campaign_deadline_seconds",
        "cases",
        "raw_cli_output_retained",
        "overall_status",
        "captured_utc",
        "frames",
    }
    assert set(doc) == allowed - ({"frames"} if "frames" not in doc else set())
    assert doc["container_name"] == "opennv-rosetta-lab"
    assert doc["network_mode"] == "none"
    assert doc["raw_cli_output_retained"] is False

    def keys(value):
        if isinstance(value, dict):
            yield from value.keys()
            for child in value.values():
                yield from keys(child)
        elif isinstance(value, list):
            for child in value:
                yield from keys(child)

    assert not {"stdout", "stderr", "debug_dump", "raw_cli_output"} & set(keys(doc))


def test_capture_cases_match_exact_manifest_allowlists_and_recorded_outcomes():
    for key in CAPTURE_HASHES:
        doc = capture(key)
        plan = manifest(doc["case_set_id"])
        assert plan["case_set_id"] == doc["case_set_id"]
        assert plan["platform_scope"] == "Arista EOS documented CLI for a cEOS lab candidate"
        expected_by_id = {row["id"]: row["expected"] for row in plan["cases"]}
        manifest_by_id = {row["id"]: row for row in plan["cases"]}
        assert [row["id"] for row in doc["cases"]] == list(expected_by_id)
        for row in doc["cases"]:
            allowed = expected_by_id[row["id"]]
            steps = manifest_by_id[row["id"]]["steps"]
            submitted = [item for item in row["commands"] if item["command"] != "end"]
            assert [item["command"] for item in submitted] == [step["command"] for step in steps]
            assert [item["mode"] for item in submitted] == [step["mode"] for step in steps]
            assert row["expected_readback"] == allowed
            assert set(row["readback"]) <= set(allowed)
            assert row["missing"] == [line for line in allowed if line not in row["readback"]]
            assert row["status"] in {
                "passed",
                "cli_rejected",
                "readback_mismatch",
                "prompt_mismatch",
                "prompt_timeout",
            }
            commands = row["commands"]
            assert [item["index"] for item in commands] == list(range(len(commands)))
            for item in commands:
                assert item["status"] in {
                    "accepted",
                    "cli_rejected",
                    "unexpected_prompt",
                    "prompt_timeout",
                    "not_run",
                }
                assert type(item["attempts"]) is int
                assert item["attempts"] >= 0
                assert (item["status"] == "not_run") == (item["attempts"] == 0)
            if row["status"] == "passed":
                assert row["cli_status"] == "accepted"
                assert not row["missing"]
            if "failed_command_index" in row:
                failed = commands[row["failed_command_index"]]
                assert failed["command"] == row["failed_command"]
                assert failed["status"] == row["cli_status"]
                assert row["failure_category"] == row["cli_status"]
        expected_overall = (
            "passed" if all(row["status"] == "passed" for row in doc["cases"]) else "mismatches"
        )
        assert doc["overall_status"] == expected_overall


def test_early_prompt_states_are_unknown_and_trial_two_has_no_debug_fields():
    for key in ("carrier/trial-1.json", "carrier/trial-2.json", "carrier/trial-3.json"):
        doc = capture(key)
        for row in doc["cases"]:
            if row["status"] == "prompt_mismatch":
                assert row["cli_status"] == "unexpected_prompt"
                assert row["failure_category"] == "unexpected_prompt"
                assert all(item["status"] != "cli_rejected" for item in row["commands"])
    trial2 = capture("carrier/trial-2.json")
    for row in trial2["cases"]:
        for item in row["commands"]:
            assert set(item) == {"index", "command", "mode", "status", "attempts"}
    assert capture("carrier/trial-2.json")["overall_status"] == "mismatches"
    assert capture("carrier/trial-3.json")["overall_status"] == "mismatches"
    assert capture("carrier/trial-4.json")["overall_status"] == "passed"


def test_known_attempt_counts_and_explicit_cli_errors_are_preserved():
    first = capture("carrier/trial-1.json")
    for case_id, command in (
        ("qinq-priority", "switchport dot1q priority tag transmit"),
        ("qinq-ethertype", "switchport dot1q ethertype 0x9100"),
    ):
        row = next(item for item in first["cases"] if item["id"] == case_id)
        assert row["status"] == "cli_rejected"
        assert row["failed_command"] == command
        attempt = row["commands"][row["failed_command_index"]]
        assert attempt["status"] == "cli_rejected"
        assert attempt["attempts"] == 3
        assert attempt["cli_reason"] == "unavailable_command"

    trial2 = capture("carrier/trial-2.json")
    routing = next(item for item in trial2["cases"] if item["id"] == "enable-routing")
    assert routing["commands"][1]["status"] == "accepted"
    assert routing["commands"][1]["attempts"] == 2
    for trial in (trial2, capture("carrier/trial-3.json")):
        for case_id, command in (
            ("ldp-patch", "connector pseudowire ldp LABPW"),
            ("bgp-vpls-af", "address-family vpls"),
        ):
            row = next(item for item in trial["cases"] if item["id"] == case_id)
            failed = row["commands"][row["failed_command_index"]]
            assert failed["command"] == command
            assert failed["status"] == "unexpected_prompt"


def test_successful_case_readbacks_and_combined_final_carrier_readback_round_trip():
    final = capture("carrier/trial-4.json")
    combined = []
    for row in final["cases"]:
        assert row["status"] == "passed"
        readback = "\n".join(row["readback"])
        candidate = parse("eos", readback)
        assert parse("eos", translate("eos", candidate)) == candidate
        combined.extend(row["readback"])
    candidate = parse("eos", "\n".join(combined))
    assert parse("eos", translate("eos", candidate)) == candidate

    qinq = capture("qinq/trial-1.json")
    for row in qinq["cases"]:
        assert row["status"] == "passed"
        candidate = parse("eos", "\n".join(row["readback"]))
        assert parse("eos", translate("eos", candidate)) == candidate


def test_manifest_alias_repairs_are_reflected_in_successful_final_capture():
    v2, v3, v4 = (manifest(f"eos-carrier-v{i}") for i in (2, 3, 4))

    def case(data, name):
        return next(row for row in data["cases"] if row["id"] == name)

    assert case(v2, "ldp-ethernet-pw")["expected"][1] == "   pseudowire"
    assert case(v3, "ldp-ethernet-pw")["expected"][1] == "   pseudowires"
    assert "connector interface Ethernet3" in case(v3, "ldp-patch")["steps"][3]["command"]
    assert "connector 1 interface Ethernet3" in case(v4, "ldp-patch")["steps"][3]["command"]
    assert case(capture("carrier/trial-3.json"), "ldp-ethernet-pw")["status"] == "passed"
    assert case(capture("carrier/trial-4.json"), "ldp-patch")["status"] == "passed"
    assert case(capture("carrier/trial-4.json"), "bgp-vpls-af")["status"] == "passed"


def test_qinq_frames_are_complete_and_worker_digest_matches_capture():
    doc = capture("qinq/trial-1.json")
    frames = doc["frames"]
    assert frames["status"] == "passed"
    worker_bytes = (ROOT / "lab/eos/qinq/frames.py").read_bytes()
    assert frames["worker_sha256"] == hashlib.sha256(worker_bytes).hexdigest()
    assert hashlib.sha256(worker_bytes + b"# mutation\n").hexdigest() != frames["worker_sha256"]
    assert len(frames["rows"]) == len(CASES) == 7
    assert complete(frames["rows"]) is True
    for row, (case, _, _, expected) in zip(frames["rows"], CASES, strict=True):
        assert row["case"] == case
        assert row["sent"] == 3
        assert row["unexpected"] == 0
        assert row["matched"] == (3 if expected is not None else 0)
    wrong_outer = next(row for row in frames["rows"] if row["case"] == "wrong-outer")
    assert wrong_outer == {"case": "wrong-outer", "sent": 3, "matched": 0, "unexpected": 0}

    mutated = json.loads(json.dumps(frames["rows"]))
    mutated[0]["matched"] = 2
    assert complete(mutated) is False
    mutated = json.loads(json.dumps(frames["rows"]))
    mutated[0]["unexpected"] = 1
    assert complete(mutated) is False
    mutated = json.loads(json.dumps(frames["rows"]))
    mutated[0]["matched"] = 4
    with pytest.raises(ValueError):
        complete(mutated)
    with pytest.raises(ValueError):
        complete(frames["rows"][:-1])
    malformed = json.loads(json.dumps(frames["rows"]))
    malformed[0]["debug"] = "unexpected"
    with pytest.raises(ValueError):
        complete(malformed)


def test_packet_auxdata_vlan_tag_is_restored_with_reported_tpid():
    from lab.eos.qinq.frames import TAG

    macs = bytes.fromhex("020000000001020000000002")
    payload = struct.pack("!H", 0x88B5) + b"synthetic"
    stripped = macs + payload
    valid_vlan = 1 << 4
    valid_tpid = 1 << 6
    ancillary = [
        (
            SOL_PACKET,
            PACKET_AUXDATA,
            struct.pack("=IIIHHHH", valid_vlan | valid_tpid, 64, 64, 12, 14, 301, 0x88A8),
        )
    ]
    restored = restore(stripped, ancillary)
    assert restored == macs + struct.pack("!HH", 0x88A8, 301) + payload

    default_tpid = [
        (SOL_PACKET, PACKET_AUXDATA, struct.pack("=IIIHHHH", valid_vlan, 64, 64, 12, 14, 301, 0))
    ]
    assert restore(stripped, default_tpid) == macs + struct.pack("!HH", TAG, 301) + payload
    invalid_vlan = [
        (SOL_PACKET, PACKET_AUXDATA, struct.pack("=IIIHHHH", 0, 64, 64, 12, 14, 301, 0x88A8))
    ]
    assert restore(stripped, invalid_vlan) == stripped
