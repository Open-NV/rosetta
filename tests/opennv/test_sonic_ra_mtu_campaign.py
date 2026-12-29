"""Offline fixed-plan validation for the SONiC RA MTU campaign."""

import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import safe_fixture
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.sonic_paths import validate as validate_native

ROOT = Path(__file__).resolve().parents[2]
PLAN_PATH = ROOT / "lab/sonic/campaign-ra-mtu-6.json"
PLAN = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
BASE = json.loads((ROOT / "lab/sonic/campaign-ecmp-ra-9.json").read_text(encoding="utf-8"))
CASES = {
    item["id"]: item
    for item in json.loads((ROOT / "fixtures/research/sonic.json").read_text(encoding="utf-8"))
    if item["id"].startswith("sonic-ra-mtu-")
}


def test_fixed_manifest_reuses_the_pinned_offline_sonic_image_and_limits():
    assert PLAN["campaign_id"] == "sonic-ra-mtu-6"
    for key in ("artifact_sha256", "image_config_id", "build_label", "source_revision", "limits"):
        assert PLAN[key] == BASE[key]
    assert PLAN["excluded"] == ["MACsec fixtures"]
    assert len(PLAN["source_fixture_ids"]) == len(set(PLAN["source_fixture_ids"])) == 6
    assert all(case_id.startswith("sonic-ra-mtu-") for case_id in PLAN["source_fixture_ids"])
    assert set(PLAN["source_fixture_ids"]) == set(CASES)


@pytest.mark.parametrize("case_id", PLAN["source_fixture_ids"])
def test_primary_rows_are_valid_typed_native_round_trips(case_id):
    case = CASES[case_id]
    payload = safe_fixture(case)
    checked = validate_native(case["native"])
    assert checked.unverified_tables == checked.unverified_fields == checked.invalid_fields == 0
    model = parse("sonic", case["native"])
    assert json.loads(translate("sonic", model)) == payload


def test_manifest_rows_are_valid_and_native_shapes_match_their_case_ids():
    for case_id, case in CASES.items():
        assert case["id"] == case_id
        assert case["feature"] == "ipv6-ra-mtu"
        assert isinstance(json.loads(case["native"]), dict)
    assert (
        "nd_mtu"
        not in json.loads(CASES["sonic-ra-mtu-vlan-interval-omitted"]["native"])["VLAN_INTERFACE"][
            "Vlan241"
        ]
    )


def test_bad_nd_mtu_values_are_not_included_as_primary_lab_rows():
    for case in CASES.values():
        native = json.loads(case["native"])
        for table in ("INTERFACE", "VLAN_INTERFACE", "PORTCHANNEL_INTERFACE", "VLAN_SUB_INTERFACE"):
            for fields in native.get(table, {}).values():
                if "nd_mtu" in fields:
                    assert isinstance(fields["nd_mtu"], str)
                    assert fields["nd_mtu"].isdigit()
                    assert 1 <= int(fields["nd_mtu"]) <= 65535


@pytest.mark.parametrize("bad", ["0", "65536", "01", "-1"])
def test_bounds_and_noncanonical_shapes_are_not_treated_as_primary_valid_cases(bad):
    source = json.dumps({"INTERFACE": {"Ethernet40": {"nd_mtu": bad}}})
    with pytest.raises(ConfigError):
        parse("sonic", source)
