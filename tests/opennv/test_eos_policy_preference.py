"""Keep the inbound action tied to the right peer, prefix, and direction."""

import json
from pathlib import Path

import pytest

from lab.eos.policy import invoke, session
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2]
EXAMPLES = {
    row["id"]: row["native"]
    for row in json.loads((BASE / "fixtures/research/eos.json").read_text())
    if row["id"] in {"eos-prefix-list-route-map", "eos-bgp-inbound-policy-complete"}
}
CONFIG = EXAMPLES["eos-bgp-inbound-policy-complete"]
HEADER = "Network Next Hop Metric LocPref Weight Path\n"
ROW = "* >Ec 203.0.113.0/25 192.0.2.102 0 150 0 64513 i\n"


def test_retain_original_fragment_and_demonstrate_exact_missing_context():
    fragment = EXAMPLES["eos-prefix-list-route-map"]
    with pytest.raises(ConfigError):
        parse("eos", fragment)
    completed = fragment.replace(
        "router bgp 64512\n", "router bgp 64512\n   neighbor 198.51.100.1 remote-as 64513\n"
    )
    model = parse("eos", completed)
    assert parse("eos", translate("eos", model)) == model
    assert not check_references(model)


def test_complete_peer_has_distinct_policies_and_preference_only_on_import():
    model = parse("eos", CONFIG)
    assert not check_references(model)
    assert parse("eos", translate("eos", model)) == model
    bgp = model[ROOT]["routing"]["bgp"]
    assert bgp["config"]["local-as"] == 64512
    (peer,) = bgp["neighbor"]
    assert peer["address"] == "192.0.2.102"
    assert peer["config"]["remote-as"] == 64513
    controls = peer["config"]["peer-controls"]
    assert (controls["route-map-in"], controls["route-map-out"]) == ("LAB-PEER-IN", "LAB-EOS-OUT")
    maps = {m["name"]: m["statement"][0] for m in model[ROOT]["routing-policy"]["route-map"]}
    assert maps["LAB-PEER-IN"]["local-preference"] == 150
    assert "local-preference" not in maps["LAB-EOS-OUT"]
    steps = session.preference_steps()
    assert len(steps) == len(session.STEPS) + 1
    assert steps[steps.index(("match ip address prefix-list LAB-PEER-IN", "route-map")) + 1] == (
        "set local-preference 150",
        "route-map",
    )


@pytest.mark.parametrize(
    "old,new",
    [
        ("local-preference 150", "local-preference 100"),
        ("203.0.113.0/25", "203.0.113.0/24"),
        ("remote-as 64513", "remote-as 64514"),
        ("route-map LAB-PEER-IN in", "route-map LAB-EOS-OUT in"),
    ],
)
def test_device_comparison_detects_policy_drift(old, new):
    result = check_device("eos", CONFIG, readback=CONFIG.replace(old, new))
    assert result.comparison == "different"
    assert result.changed_fields


@pytest.mark.parametrize(
    "table",
    [
        HEADER + ROW.replace("0 150 0", "150 100 0"),
        HEADER + ROW.replace("0 150 0", "0 100 150"),
        HEADER + ROW.replace("64513", "64514"),
        HEADER + ROW.replace("192.0.2.102", "192.0.2.101"),
        HEADER + ROW + ROW,
        HEADER + ROW + ROW.replace("203.0.113.0", "203.0.113.128"),
        HEADER.replace("Metric LocPref", "LocPref Metric") + ROW,
        HEADER + ROW.replace(">", " "),
    ],
)
def test_reject_preference_in_wrong_field_or_on_wrong_route(table):
    with pytest.raises(invoke.PolicyError):
        invoke.inbound_preference(table)


def test_extract_selected_preference_and_keep_separate_capture(tmp_path, monkeypatch):
    plain = invoke.inbound_preference(HEADER + ROW)
    assert plain["local_preference"] == 150
    assert plain["selected"] == ROW.split("Ec ", 1)[1].strip()
    extended = HEADER.replace("Metric", "Metric AIGP") + ROW.replace("0 150", "0 - 150")
    assert invoke.inbound_preference(extended)["local_preference"] == 150
    with pytest.raises(invoke.PolicyError):
        invoke.inbound_preference(extended.replace("0 - 150", "0 150 100"))
    monkeypatch.setenv("ROSETTA_CACHE_DIR", str(tmp_path))
    assert (
        invoke.save_evidence({"inbound_path_samples": [plain, plain]}).parent
        == tmp_path / "policy-preference"
    )


def test_live_preference_matches_the_intended_policy_and_peer():
    folder = BASE / "fixtures/captures/eos/policy-preference"
    readback = (folder / "preference.cfg").read_text()
    assert check_device("eos", CONFIG, readback=readback).comparison == "equivalent-model"
    exchange = json.loads((folder / "exchange.json").read_text())
    assert exchange["container_network_mode"] == "none"
    assert exchange["synthetic_policy"] == {
        "accepted_inbound": "203.0.113.0/25",
        "denied_inbound": "203.0.113.128/25",
        "accepted_outbound": "198.51.100.0/25",
        "denied_outbound": "198.51.100.128/25",
    }
    checks = exchange["checks"]
    first, second = checks["inbound_path_samples"]
    assert first == second
    assert first["local_preference"] == 150
    assert first["header"] == "Network Next Hop Metric AIGP LocPref Weight Path"
    fields = first["selected"].split()
    assert fields[:2] == ["203.0.113.0/25", "192.0.2.102"]
    assert fields[2:] == ["0", "-", "150", "0", "64513", "i"]
    assert checks["outbound_exact_set"] == ["198.51.100.0/25"]
    for label in (
        "inbound_allowed_selected_via_peer",
        "inbound_denied_absent",
        "inbound_rechecked_after_export",
        "both_export_candidates_selected_locally",
        "outbound_denied_absent",
        "accepted_inbound_absent_after_withdrawal",
        "local_allowed_export_still_present",
        "local_denied_export_still_present",
    ):
        assert checks[label] is True
