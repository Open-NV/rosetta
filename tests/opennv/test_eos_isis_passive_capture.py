"""Replay the filtered active/passive IS-IS trials including failures."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.isis.passive import invoke
from opennv_rosetta import ROOT, check_device, parse, translate

ROOT_PATH = Path(__file__).resolve().parents[2]
TRIALS = ROOT_PATH / "fixtures/captures/eos/isis/passive"
TRIAL_DIGESTS = (
    "3ebb03a08c95c96363453cbe2140da2ffbbaa6709325c77fcbbeb5d4e95ae981",
    "b81dfaa5f3abffddd7c241bf060023d04c9c947641dd9f442664565e318b1451",
    "fe4a9887d21612299b704db276d713011573184e6a94c8d0ce237cf05d942c42",
    "bd0785d90a0a5579baa4325f5f0e34e32f92152e08fe0bbcd678905139e65fe6",
    "6976d89c2590cdbd73c08a4c9d54e394b5808589ea2fadcd5b00e885d2efb745",
    "3d2c332428040521ee2a0daa13d861a2a8ad5ab8f4192e838596df7abe030458",
)
STAGES = [
    "baseline-positive",
    "interface-passive",
    "interface-recovery",
    "process-passive",
    "process-recovery",
]


def checked_record(number):
    directory = TRIALS / f"trial-{number}"
    raw = (directory / "provenance.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == TRIAL_DIGESTS[number - 1]
    meta = json.loads(raw)
    assert meta["trial"] == number and meta["removed"]
    assert set(meta["artifact_sha256"]) == {"baseline.json", "observations.json"}
    for name, digest in meta["artifact_sha256"].items():
        assert hashlib.sha256((directory / name).read_bytes()).hexdigest() == digest
    record = json.loads((directory / "observations.json").read_bytes())
    assert record["config_sha256"] == meta["artifact_sha256"]["baseline.json"]
    assert record["worker_sha256"] == meta["runner_sha256"]["lab/eos/isis/passive/worker.py"]
    assert record["network_mode"] == "none" and not record["data_forwarding_asserted"]
    assert not record["raw_cli_retained"] and record["peer_hold_seconds"] == 9
    assert record["matched"] == (meta["exit_code"] == 0)
    baseline = json.loads((directory / "baseline.json").read_bytes())
    assert baseline["case_set_id"] == record["source_case_set_id"]
    assert baseline["overall_status"] == "passed" and not baseline["raw_cli_output_retained"]
    return baseline, record


def round_trip(process, selected):
    assert selected[0] == "interface Ethernet1"
    text = (
        "\n".join([*process, "!", selected[0], *(" " + line.strip() for line in selected[1:]), "!"])
        + "\n"
    )
    model = parse("eos", text)
    assert parse("eos", translate("eos", model)) == model
    return model


@pytest.mark.parametrize("number", range(1, len(TRIAL_DIGESTS) + 1))
def test_eos_observations(number):
    baseline, report = checked_record(number)
    process, link = (case["readback"] for case in baseline["cases"])
    active = round_trip(process, link)
    passed = [case for case in report["cases"] if case["status"] == "passed"]
    assert [case["id"] for case in passed] == STAGES[: len(passed)]
    assert len(passed) == (1 if number < 3 else 5 if report["matched"] else 4)
    for case in passed:
        passive = case["id"].endswith("-passive")
        assert case["passive"] is passive
        assert case["verified_peer_sends_and_suppression"] is passive
        assert case["neighbor_wait_seconds"] == (20 if passive else 11)
        states = case["neighbor_samples"]
        assert len(states) >= 3 and all(state is (not passive) for state in states)
        selected = case["interface_readback"]
        assert set(selected) == invoke.BASE_INTERFACE | ({"isis passive"} if passive else set())
        model = round_trip(process, selected)
        if passive:
            assert model[ROOT]["routing"]["isis-process"][0]["interface"][0]["passive"]
            assert model == round_trip([*process, "   passive ethernet 1"], link)
        else:
            assert model == active
    if not report["matched"]:
        assert report["cases"][-1]["status"] == "failed"
        assert report["failure_code"] == (
            "interface-passive-expiry" if number < 3 else "process-recovery-config"
        )


def test_router_no_passive_removed_ethernet_activation_in_both_sampled_readbacks():
    baseline, report = checked_record(5)
    process, link = (case["readback"] for case in baseline["cases"])
    assert report["reason"] == "readback-missing-base"
    original = "\n".join([*process, "!", *link]) + "\n"
    first, repeat = report["process_reset_observations"]
    assert first == repeat
    for observation in (first, repeat):
        assert observation["missing"] == ["isis enable EOS-ISIS-LAB"]
        assert observation["unrecognized_count"] == 0
        assert set(observation["selected"]) == invoke.BASE_INTERFACE - set(observation["missing"])
        rows = observation["selected"]
        changed = "\n".join([*process, "!", rows[0], *("   " + line for line in rows[1:])]) + "\n"
        assert changed == original.replace("   isis enable EOS-ISIS-LAB\n", "")
        audit = check_device("eos", original, readback=changed)
        assert audit.candidate.round_trip and not audit.readback.round_trip
        assert audit.comparison == "unavailable" and not audit.passed_offline_checks


def test_interface_reset_after_process_passive_kept_activation_and_recovered_adjacency():
    _, report = checked_record(6)
    assert report["process_reset_mode"] == "interface" and report["matched"]
    assert [c["id"] for c in report["cases"]] == STAGES
    (reset,) = report["process_reset_observations"]
    assert not reset["missing"] and reset["unrecognized_count"] == 0
    assert set(reset["selected"]) == invoke.BASE_INTERFACE
    assert report["cases"][-1]["interface_readback"] == reset["selected"]
    assert all(report["cases"][-1]["neighbor_samples"])
