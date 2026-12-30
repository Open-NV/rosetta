"""Replay the sanitized autonomous CLI observation independently of QEMU."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.c8000v import replay_accounting as probe
from opennv_rosetta import check_device, parse, translate

ROOT = Path(__file__).parents[2]
TRIAL = ROOT / "fixtures/captures/iosxe/c8000v-accounting/trial-1"
OBSERVATIONS = json.loads((TRIAL / "observations.json").read_bytes())
META = json.loads((TRIAL / "provenance.json").read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def test_isolated_trial_identity_and_checksums():
    assert META["platform"] == "iosxe" and META["release"] == "17.18.5"
    assert META["candidate"] == "lab/c8000v/accounting.cfg"
    assert META["runner_revision"] == "01a46b7d9e30644629a8d63a450d0bd508248514"
    assert META["runner_sha256"][META["candidate"]] == probe.EXPECTED
    assert META["runner_sha256"]["lab/c8000v/replay_accounting.py"] == digest(
        Path(probe.__file__).read_bytes()
    )
    assert META["resources"] == {
        "cpus": 1,
        "container_memory_gib": 6,
        "network": "none",
        "host_mounts": False,
    }
    assert META["removed"] is True
    assert datetime.fromisoformat(META["started_utc"]) < datetime.fromisoformat(
        META["finished_utc"]
    )
    names = {"matched-1.cfg", "matched-2.cfg", "observations.json"}
    assert {f.name for f in TRIAL.iterdir()} == names | {"provenance.json"}
    assert META["artifact_sha256"] == {name: digest((TRIAL / name).read_bytes()) for name in names}
    assert (
        digest((TRIAL / "provenance.json").read_bytes())
        == "b9551065d8d7275b5236e7bcfb1fc68872a8c127e31cba75508c3f81281a1590"
    )


def test_observations_reproduce_the_extracted_wire_format():
    raw = "ROSETTA-C8000V accounting v1\n" + "".join(
        f"{r['index']}|{r['status']}|0|{int(r['first'])}|{int(r['second'])}\n" for r in OBSERVATIONS
    )
    assert digest(raw.encode("ascii")) == META["projection_sha256"]
    assert probe.decode(raw) == OBSERVATIONS
    assert META["expected_lines"] == len(OBSERVATIONS) == 19
    assert META["accepted"] == sum(row["status"] == "accepted" for row in OBSERVATIONS)
    assert META["matched_both"] == sum(row["first"] and row["second"] for row in OBSERVATIONS)
    assert META["exit_code"] == (0 if META["matched_both"] == 19 else 3)
    assert [r["index"] for r in OBSERVATIONS if not (r["first"] and r["second"])] == [14, 15, 16]


@pytest.mark.parametrize("read_number,field", [(1, "first"), (2, "second")])
def test_scoped_readback_preserves_exact_matched_lines_in_plan_order(read_number, field):
    expected = [row["input"] for row in OBSERVATIONS if row[field]]
    native = (TRIAL / f"matched-{read_number}.cfg").read_text()
    assert native.splitlines() == expected
    model = parse("iosxe", native)
    assert parse("iosxe", translate("iosxe", model)) == model
    comparison = check_device("iosxe", probe.PLAN.read_text(), readback=native)
    assert comparison.candidate.round_trip and comparison.readback.round_trip
    assert "aaa-access-review-required" in comparison.candidate.issues
    assert not comparison.passed_offline_checks
    assert (comparison.comparison == "identical") == (len(expected) == 19)
