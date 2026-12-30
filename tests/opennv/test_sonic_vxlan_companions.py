"""Complete SONiC VXLAN companions for the two incomplete research fragments."""

import json
from pathlib import Path

import pytest

from lab.sonic import vxlan_cases
from opennv_rosetta import check_device
from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_vxlan import parse, render

ROOT = Path(__file__).resolve().parents[2]
RESEARCH_PATH = ROOT / "fixtures/research/sonic.json"
PLAN_PATH = ROOT / "lab/sonic/campaign-vxlan-companions-4.json"
RESEARCH = {row["id"]: row for row in json.loads(RESEARCH_PATH.read_text(encoding="utf-8"))}
PLAN = json.loads(PLAN_PATH.read_text(encoding="utf-8"))

ORIGINAL_IDS = ("sonic-vxlan-tunnel", "sonic-vxlan-evpn-vlan")
CAMPAIGN_IDS = tuple(
    key + "-complete-" + style for key in ORIGINAL_IDS for style in ("prefixed", "numeric")
)


def _companion(*, evpn: bool, map_name: str) -> dict:
    db = {
        "VLAN": {"Vlan120": {"vlanid": "120"}},
        "VXLAN_TUNNEL": {"vtep1": {"src_ip": "192.0.2.20"}},
        "VXLAN_TUNNEL_MAP": {f"vtep1|{map_name}": {"vlan": "Vlan120", "vni": "10120"}},
    }
    if evpn:
        db["VXLAN_EVPN_NVO"] = {"nvo1": {"source_vtep": "vtep1"}}
    return db


def test_original_research_fragments_remain_incomplete_and_unmodified():
    for fixture_id in ORIGINAL_IDS:
        native = json.loads(RESEARCH[fixture_id]["native"])
        assert "VLAN" not in native
        assert "vlan" not in next(iter(native["VXLAN_TUNNEL_MAP"].values()))
        with pytest.raises(ConfigError, match="VLAN/VNI map value"):
            parse(RESEARCH[fixture_id]["native"])


@pytest.mark.parametrize("map_name", ["Vlan120", "map_10120_Vlan120"])
@pytest.mark.parametrize("evpn", [False, True], ids=["tunnel-map", "evpn-nvo"])
def test_complete_companions_round_trip_and_preserve_unrelated_config(map_name, evpn):
    native = _companion(evpn=evpn, map_name=map_name)
    config = parse(json.dumps(native))
    assert parse(json.dumps(render(config))) == config

    existing = {"KEEP_TABLE": {"keep": {"value": "untouched"}}}
    merged = render(config, existing)
    assert merged["KEEP_TABLE"] == existing["KEEP_TABLE"]
    assert merged["VLAN"] == native["VLAN"]
    assert merged["VXLAN_TUNNEL_MAP"] == native["VXLAN_TUNNEL_MAP"]
    assert ("VXLAN_EVPN_NVO" in merged) is evpn


def test_campaign_uses_only_existing_complete_runner_fixtures():
    assert PLAN["schema"] == "opennv-rosetta-sonic-campaign/v1"
    assert PLAN["campaign_id"] == "sonic-vxlan-companions-4"
    assert tuple(PLAN["source_fixture_ids"]) == CAMPAIGN_IDS
    assert not set(PLAN["source_fixture_ids"]) & set(ORIGINAL_IDS)
    for fixture_id in CAMPAIGN_IDS:
        native = RESEARCH[fixture_id]["native"]
        parse(native)
        assert parse(json.dumps(render(parse(native)))) == parse(native)


def test_schema_controls_are_separate_from_the_applied_campaign():
    cases = vxlan_cases.examples()
    assert len(cases) == 31 and set(CAMPAIGN_IDS) < cases.keys()
    expected_valid = set(CAMPAIGN_IDS) | {
        "sonic-vxlan-control-" + suffix
        for suffix in (
            "dotted-map",
            "dotted-nvo",
            "tunnel-1vtep",
            "tunnel-vtep-1",
            "tenant-blue",
            "map-10120-vlan120",
            "vni-1",
            "vni-16777215",
            "bridge-2",
            "bridge-4094",
        )
    }
    for key, row in cases.items():
        result = check_device("sonic", json.dumps(row))
        assert result.candidate.round_trip == (key in expected_valid), key
        if key.endswith("-complete-numeric"):
            assert result.candidate.issues == ("sonic-vxlan-numeric-vlan-release-review-required",)
        if key in CAMPAIGN_IDS:
            original = ORIGINAL_IDS[int(key.startswith(ORIGINAL_IDS[1]))]
            data = json.loads(RESEARCH[original]["native"])
            data["VLAN"] = {"Vlan120": {"vlanid": "120"}}
            data["VXLAN_TUNNEL_MAP"]["vtep1|Vlan120"]["vlan"] = (
                "120" if key.endswith("-numeric") else "Vlan120"
            )
            assert row == data


@pytest.mark.parametrize(
    "value", ["121", "garbage", "1", "4095", "Vlan120", None, False, 120.0, [], {}]
)
def test_conflicting_vlan_identity_never_merges(value):
    native = json.loads(RESEARCH[CAMPAIGN_IDS[0]]["native"])
    config = parse(json.dumps(native))
    native["VLAN"]["Vlan120"]["vlanid"] = value
    with pytest.raises(ConfigError):
        parse(json.dumps(native))
    with pytest.raises(ConfigError):
        render(config, native)
    assert not check_device("sonic", json.dumps(native)).candidate.round_trip
