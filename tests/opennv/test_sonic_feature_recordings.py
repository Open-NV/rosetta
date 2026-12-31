"""Reconcile CONFIG_DB storage, SONiC image validation and Rosetta checks."""

import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

from lab.sonic import feature_schema as worker
from lab.sonic.recorded_runner import runner_path
from opennv_rosetta import ConfigError, check_device, parse

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/sonic"
SCHEMA = CAPTURES / "feature-schema/trial-1"
CAMPAIGN = CAPTURES / "campaigns/sonic-feature-24"
RAW = (SCHEMA / "observations.json").read_bytes()
OBSERVED = json.loads(RAW)


def test_service_policy_pins():
    facts = json.loads((SCHEMA / "provenance.json").read_bytes())
    assert (
        facts["artifact_sha256"] == worker.ARCHIVE and facts["image_config_id"] == worker.IMAGE_PIN
    )
    assert facts["removed"] is True and facts["exit_code"] == 0
    assert facts["input_sha256"] == sha256(worker.payload().encode()).hexdigest()
    assert facts["observations_sha256"] == sha256(RAW).hexdigest()
    for path, expected in facts["runner_sha256"].items():
        assert sha256(runner_path(path, expected).read_bytes()).hexdigest() == expected
    assert worker.check(OBSERVED) == OBSERVED
    assert (
        OBSERVED["model_sha256"]
        == "a5b6080c5ff34140aaa756c915072d365b76933bb8ce255e428a01f9eabcd09a"
    )


@pytest.mark.parametrize("name", sorted(worker.cases()))
def test_service_policy_observations(name):
    raw = json.dumps(worker.cases()[name])
    outcome = OBSERVED["results"][name]
    if name.startswith("control-"):
        if name.startswith("control-string-"):
            assert outcome == "accepted"
            assert parse("sonic", raw)
        else:
            # Upstream feature-state is a string. A spelling outside the
            # documented administrative states must still stop in Rosetta.
            assert outcome == (
                "accepted" if name == "control-bad-state" else "rejected-during-load"
            )
            with pytest.raises(ConfigError):
                parse("sonic", raw)
        return
    report = json.loads((CAMPAIGN / f"{name}.json").read_bytes())
    observed = report["sanitized_readback_config"]
    result = check_device("sonic", raw, readback=json.dumps(observed))
    assert not result.passed_offline_checks
    if name.startswith("sonic-feature-json-"):
        suffix = "global" if name.endswith("-true") else "asic"
        paired = json.loads((CAMPAIGN / f"sonic-feature-{suffix}.json").read_bytes())
        assert report["status"] == "failed" and outcome == "readback-mismatch"
        assert paired["status"] == "passed"
        assert paired["expected_config"] == observed == paired["sanitized_readback_config"]
        assert result.comparison not in {"identical", "equivalent-model"}
    else:
        assert report["status"] == "passed" and outcome == "accepted"
        assert result.comparison in {"identical", "equivalent-model"}


@pytest.mark.parametrize("mutation", ["sensitive", "extra", "drop", "unknown", "digest"])
def test_only_bounded_complete_reports_can_leave_the_schema_probe(mutation):
    data = deepcopy(OBSERVED)
    if mutation == "sensitive":
        data["log"] = "private"
    elif mutation == "extra":
        data["results"]["extra"] = "accepted"
    elif mutation == "drop":
        data["results"].pop("control-bad-state")
    elif mutation == "unknown":
        data["results"]["control-bad-state"] = "unbounded message"
    else:
        data["model_sha256"] = "wrong"
    with pytest.raises(ValueError):
        worker.check(data)


def test_storage_trial_projections_are_complete_and_separate():
    storage = json.loads((SCHEMA.parent / "storage-24/provenance.json").read_bytes())
    schema = json.loads((SCHEMA / "provenance.json").read_bytes())
    manifest = json.loads((CAMPAIGN / "manifest.json").read_bytes())
    assert storage["removed"] is True and storage["exit_code"] == 1
    assert storage["finished_utc"] < schema["started_utc"]
    assert storage["image_config_id"] == schema["image_config_id"] == worker.IMAGE_PIN
    assert storage["artifact_sha256"] == schema["artifact_sha256"] == worker.ARCHIVE
    assert (manifest["passed"], manifest["failed"]) == (22, 2)
    assert storage["capture_sha256"] == {
        path.name: sha256(path.read_bytes()).hexdigest() for path in CAMPAIGN.glob("*.json")
    }
    assert len(storage["capture_sha256"]) == 25
