"""Compare the unmodified VS storage archive to the separate YANG experiment."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pytest

from lab.sonic import vxlan_cases, vxlan_schema
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/sonic"
SCHEMA = CAPTURES / "vxlan-schema/trial-1"
RAW = (SCHEMA / "observations.json").read_bytes()
OBSERVATIONS = json.loads(RAW)
READBACKS = OBSERVATIONS["results"]
EXAMPLES = vxlan_cases.examples()
FIXTURES = {r["id"]: r for r in json.loads(vxlan_cases.FIXTURES.read_bytes())}


def test_packaged_validator_keeps_controls_and_flags_separate_from_storage():
    manifest = json.loads((SCHEMA / "provenance.json").read_bytes())
    # The shared launcher has changed since the trial. Pin the bytes at the
    # recorded Git revision and continue checking the dedicated probe files.
    assert manifest["runner_revision"] == "bc2788fdd2263da48d152899c06ba4e2b36a9ef8"
    runners = dict(manifest["runner_sha256"])
    assert runners.pop("lab/sonic/run.sh") == (
        "a05cfcb64e1fea59310c35b1055301d1bb031a82ca7175573cb0d3ecb9443132"
    )
    for path, expected in runners.items():
        assert sha256((ROOT / path).read_bytes()).hexdigest() == expected
    assert manifest["input_sha256"] == sha256(vxlan_cases.payload()).hexdigest()
    assert manifest["observations_sha256"] == sha256(RAW).hexdigest()
    assert manifest["artifact_sha256"] == vxlan_cases.ARCHIVE
    assert manifest["image_config_id"] == vxlan_cases.IMAGE
    assert manifest["removed"] and manifest["exit_code"] == 0
    assert (
        OBSERVATIONS["model_sha256"]
        == "3aadfba4162790d72f7c26180331ee7bf4912c538e85be991aff0a97d0ff0801"
    )
    assert READBACKS.keys() == EXAMPLES.keys()
    assert set(READBACKS.values()) <= vxlan_schema.STATUSES
    assert Counter(READBACKS.values()) == {"accepted": 13, "rejected-during-load": 18}
    for name, raw in EXAMPLES.items():
        candidate = check_device("sonic", json.dumps(raw))
        if name == "sonic-vxlan-control-missing-vlan-table":
            assert READBACKS[name] == "accepted"
            assert not candidate.candidate.round_trip
        elif name.endswith("-complete-numeric"):
            assert READBACKS[name] == "rejected-during-load"
            assert candidate.candidate.issues == (
                "sonic-vxlan-numeric-vlan-release-review-required",
            )
            assert candidate.candidate.round_trip and not candidate.passed_offline_checks
        else:
            assert candidate.passed_offline_checks == (READBACKS[name] == "accepted"), name


@pytest.mark.parametrize("suffix", ["companions-4", "boundaries-8"])
def test_every_stored_row_matches_the_corresponding_schema_input(suffix):
    campaign = "sonic-vxlan-" + suffix
    folder = CAPTURES / "campaigns" / campaign
    manifest = json.loads((folder / "manifest.json").read_bytes())
    plan = json.loads((ROOT / f"lab/sonic/campaign-vxlan-{suffix}.json").read_bytes())
    assert manifest["failed"] == 0 and manifest["passed"] == int(suffix[-1])
    assert manifest["artifact_sha256"] == vxlan_cases.ARCHIVE
    assert manifest["image_config_id"] == vxlan_cases.IMAGE
    assert {row["case_id"] for row in manifest["cases"]} == set(plan["source_fixture_ids"])
    for summary in manifest["cases"]:
        name = summary["case_id"]
        case = json.loads((folder / (name + ".json")).read_bytes())
        source = name.replace("sonic-vxlan-vs-", "sonic-vxlan-control-")
        original = FIXTURES[name]["native"]
        actual = case["sanitized_readback_config"]
        assert case["status"] == summary["status"] == "passed"
        assert actual == case["expected_config"] == EXAMPLES[source] == json.loads(original)
        assert case["input_sha256"] == summary["input_sha256"]
        assert case["provenance"]["source_fixture_id"] == name
        assert case["artifact"]["config_id"] == vxlan_cases.IMAGE
        model = parse("sonic", original)
        assert (
            parse("sonic", translate("sonic", model)) == parse("sonic", json.dumps(actual)) == model
        )
        review = check_device("sonic", original, readback=json.dumps(actual))
        assert review.comparison in ("identical", "equivalent-model")
        assert review.passed_offline_checks == (READBACKS[source] == "accepted")


@pytest.mark.parametrize(
    "name", [".vtep", "vtep.", "vtep..1", "vtep 1", "vtep|1", "/", "x" * 65, "vtep\n1"]
)
def test_compound_key_boundaries_remain_closed(name):
    raw = {"VXLAN_TUNNEL": {name: {"src_ip": "192.0.2.20"}}}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(raw))


@pytest.mark.parametrize("suffix", ["companions-4", "boundaries-8"])
def test_storage_provenance_matches_every_capture(suffix):
    folder = CAPTURES / "campaigns" / ("sonic-vxlan-" + suffix)
    info = json.loads((SCHEMA.parent / ("storage-" + suffix) / "provenance.json").read_bytes())
    assert info["removed"] and info["exit_code"] == 0
    assert info["image_config_id"] == vxlan_cases.IMAGE
    assert info["capture_sha256"] == {
        p.name: sha256(p.read_bytes()).hexdigest() for p in folder.glob("*.json")
    }
