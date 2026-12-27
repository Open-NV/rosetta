"""Fixed SONiC campaigns. These checks are independent of a guest."""

import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import safe_fixture
from opennv_rosetta.sonic_paths import validate

ROOT = Path(__file__).resolve().parents[2]
PLAN = json.loads((ROOT / "lab/sonic/campaign-services-37.json").read_text())
ACCESS = json.loads((ROOT / "lab/sonic/campaign-access-36.json").read_text())
RESEARCH = json.loads((ROOT / "lab/sonic/campaign-research-21.json").read_text())
IDS = PLAN["source_fixture_ids"] + ACCESS["source_fixture_ids"] + RESEARCH["source_fixture_ids"]
CASES = {r["id"]: r for r in json.loads((ROOT / "fixtures/research/sonic.json").read_text())}


def test_service_plan_is_disjoint_and_pins_the_same_build_and_limits():
    old = json.loads((ROOT / "lab/sonic/campaign-extra-20.json").read_text())
    for key in (
        "schema",
        "artifact_sha256",
        "image_config_id",
        "build_label",
        "source_revision",
        "limits",
    ):
        assert PLAN[key] == ACCESS[key] == RESEARCH[key] == old[key]
    assert RESEARCH["campaign_id"] == "sonic-research-21"
    assert len(RESEARCH["source_fixture_ids"]) == 21
    assert PLAN["campaign_id"] == "sonic-services-37"
    assert ACCESS["campaign_id"] == "sonic-access-36"
    assert len(ACCESS["source_fixture_ids"]) == 36
    original = json.loads((ROOT / "fixtures/captures/sonic/manifest.json").read_text())
    assert not set(IDS).intersection(r["case_id"] for r in original["cases"])
    assert not set(IDS).intersection(old["source_fixture_ids"])
    assert len(IDS) == len(set(IDS)) == 37 + 36 + 21


@pytest.mark.parametrize("key", IDS)
def test_campaign_inputs_fit_pinned_shapes_and_are_safe_for_replay(key):
    case = CASES[key]
    assert safe_fixture(case)
    report = validate(case["native"])
    assert report.unverified_tables == 0
    assert report.unverified_fields == 0
    assert report.invalid_fields == 0
