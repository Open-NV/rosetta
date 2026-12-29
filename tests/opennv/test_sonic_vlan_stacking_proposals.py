"""Keep upstream SONiC VLAN-stacking drafts isolated from supported syntax."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import parse
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).parents[2]
PROPOSALS = ROOT / "fixtures/proposals/sonic/vlan-stacking/cases.json"
SUPPORTED = ROOT / "fixtures/typed/sonic.json"


def cases():
    return json.loads(PROPOSALS.read_text())


@pytest.mark.parametrize("case", cases(), ids=lambda case: case["id"])
def test_proposal_cases_are_labeled_alternatives_with_exact_native_tables(case):
    assert case["status"] == "proposed-only"
    assert case["source"] == "https://github.com/sonic-net/SONiC/pull/915"
    assert case["source_commit"] == "656ce8e1d280ddf5754c3764488f7120059149e4"
    assert set(case["native"]) == {"VLAN_STACKING"}
    assert case["assumption"]


def test_the_two_draft_grammars_remain_structurally_distinct():
    by_grammar = {case["grammar"]: case["native"]["VLAN_STACKING"] for case in cases()}
    assert set(by_grammar) == {
        "service-vlan-cvid-list",
        "direction-action-per-cvid",
    }
    assert set(by_grammar["service-vlan-cvid-list"]["Ethernet1|100"]) == {
        "c_vlanids",
        "s_vlan_priority",
    }
    action_rows = by_grammar["direction-action-per-cvid"]
    assert set(action_rows) == {
        "Ethernet52|INGRESS|10",
        "Ethernet52|INGRESS|20",
        "Ethernet52|EGRESS|30",
    }
    assert action_rows["Ethernet52|INGRESS|10"] == {
        "action": "PUSH",
        "s_vlanid": "30",
    }
    assert action_rows["Ethernet52|EGRESS|30"] == {"action": "POP"}


@pytest.mark.parametrize("case", cases(), ids=lambda case: case["id"])
def test_supported_sonic_parser_rejects_each_proposed_table(case):
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("sonic", json.dumps(case["native"]))


def test_supported_sonic_fixtures_do_not_inherit_proposed_vlan_fields():
    supported = json.loads(SUPPORTED.read_text())
    for fixture in supported:
        native = json.loads(fixture["native"])
        expected = fixture.get("expected", {})
        assert "VLAN_STACKING" not in native, fixture["id"]
        assert "VLAN_TRANSLATION" not in native, fixture["id"]
        expected_json = json.dumps(expected)
        assert "VLAN_STACKING" not in expected_json, fixture["id"]
        assert "VLAN_TRANSLATION" not in expected_json, fixture["id"]
        assert "vlan-stacking" not in expected_json, fixture["id"]
