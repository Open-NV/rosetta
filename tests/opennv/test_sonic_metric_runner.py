"""Static checks for the isolated SONiC route-map action campaign."""

import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import safe_fixture
from opennv_rosetta.sonic_paths import validate

ROOT = Path(__file__).resolve().parents[2]
PLAN = json.loads((ROOT / "lab/sonic/campaign-route-map-actions-6.json").read_text())
FIXTURES = {
    row["id"]: row for row in json.loads((ROOT / "fixtures/research/sonic.json").read_text())
}
IDS = [
    "sonic-declared-med-75",
    "sonic-declared-med-zero",
    "sonic-declared-med-upper",
    "sonic-declared-med-preference",
    "sonic-declared-med-community",
    "sonic-declared-med-ebgp",
]


def native(case_id):
    return json.loads(FIXTURES[case_id]["native"])


def test_route_map_action_campaign_is_fixed_and_pinned():
    assert PLAN["campaign_id"] == "sonic-route-map-actions-6"
    assert PLAN["source_fixture_ids"] == IDS
    assert len(IDS) == len(set(IDS)) == 6
    assert (
        PLAN["artifact_sha256"]
        == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    assert (
        PLAN["image_config_id"]
        == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
    )


@pytest.mark.parametrize("case_id", IDS)
def test_each_action_input_is_complete_and_schema_backed(case_id):
    row = FIXTURES[case_id]
    payload = native(case_id)
    assert safe_fixture(row)
    report = validate(row["native"])
    assert report.unverified_tables == report.unverified_fields == report.invalid_fields == 0
    assert payload["ROUTE_MAP_SET"] == {"LAB-EXPORT": {"name": "LAB-EXPORT"}}
    action = payload["ROUTE_MAP"]["LAB-EXPORT|10"]
    assert action["route_operation"] == "permit"
    assert isinstance(action["set_med"], str)
    assert set(payload) in (
        {"ROUTE_MAP_SET", "ROUTE_MAP"},
        {"ROUTE_MAP_SET", "ROUTE_MAP", "BGP_GLOBALS", "BGP_NEIGHBOR", "BGP_NEIGHBOR_AF"},
    )


def test_route_map_numeric_boundaries_and_action_values_are_exact():
    actions = {case_id: native(case_id)["ROUTE_MAP"]["LAB-EXPORT|10"] for case_id in IDS}
    assert actions[IDS[0]]["set_med"] == "75"
    assert actions[IDS[1]]["set_med"] == "0"
    assert actions[IDS[2]]["set_med"] == "4294967295"
    assert actions[IDS[3]]["set_med"] == "75"
    assert actions[IDS[3]]["set_local_pref"] == "150"
    assert actions[IDS[4]]["set_med"] == "75"
    assert actions[IDS[4]]["set_community_inline"] == ["64512:1", "64512:2"]
    assert actions[IDS[5]]["set_med"] == "75"
    assert actions[IDS[5]]["set_local_pref"] == "150"
    assert actions[IDS[5]]["set_community_inline"] == ["64512:1", "64512:2"]


def test_ebgp_case_attaches_export_policy_to_explicit_neighbor_family():
    payload = native(IDS[5])
    assert payload["BGP_GLOBALS"]["default"]["local_asn"] == "64512"
    neighbor = payload["BGP_NEIGHBOR"]["default|192.0.2.2"]
    assert neighbor["asn"] == "64513"
    address_family = payload["BGP_NEIGHBOR_AF"]["default|192.0.2.2|ipv4_unicast"]
    assert address_family["route_map_out"] == ["LAB-EXPORT"]
