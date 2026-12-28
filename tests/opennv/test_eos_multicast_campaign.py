"""Only attributed, hierarchical CLI evidence from fixed cEOS plans is usable."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError, filter_readback, get_case_set
from lab.eos.campaign.validate_report import InvalidReport, validate_report
from opennv_rosetta import ROOT, parse, translate

CAPTURES = Path(__file__).parents[2] / "fixtures/captures/eos"
TRIAL = CAPTURES / "multicast/trial-1.json"


def test_multicast_allowlist_and_actual_running_readbacks():
    _, plans, _ = get_case_set("eos-multicast-v1")
    assert len(plans) == 6
    assert sum(len(p["expected"]) for p in plans) == 23
    assert validate_report(TRIAL) == [(p["id"], "passed", [], [], "roundtrip") for p in plans]
    actual = json.loads(TRIAL.read_text())
    checked = {}
    for plan, record in zip(plans, actual["cases"], strict=True):
        candidate = "\n".join(plan["expected"]) + "\n"
        readback = "\n".join(record["readback"]) + "\n"
        expected = parse("eos", candidate)
        assert parse("eos", readback) == expected == parse("eos", translate("eos", expected))
        checked[plan["id"]] = expected[ROOT]["multicast"]
    assert checked["multicast-router"]["multicast-instance"][0]["routing"] == "enabled"
    assert checked["multicast-pim-rp"]["multicast-instance"][0]["static-rp"] == [
        {"address": "192.0.2.10"}
    ]
    assert checked["multicast-pim-port"]["multicast-instance"][0]["multicast-link"] == [
        {
            "interface": "Ethernet1",
            "pim-mode": "sparse-mode",
            "dr-priority": 15,
            "hello-interval": 45,
        }
    ]
    assert checked["multicast-igmp-port"]["multicast-instance"][0]["multicast-link"] == [
        {"interface": "Ethernet1", "version": 2, "query-interval": 150}
    ]
    assert checked["multicast-snoop"]["snooping-vlan"] == [{"vlan-id": 310, "querier": True}]
    assert checked["multicast-msdp"]["msdp"]["msdp-peer"] == [
        {"address": "192.0.2.20", "disabled": True, "description": "LAB-MSDP-PEER"}
    ]


@pytest.mark.parametrize(
    "wrong_scope",
    [
        "router multicast\n   ipv6\n      routing",
        "router multicast\n   ipv4\n      vrf RED\n         routing",
        "router multicast\n   ipv4\n!\n      routing",
        "router multicast\n   ipv4\n   routing",
        "router pim sparse-mode\n   ipv4\n      routing",
    ],
)
def test_scoped_selector_cannot_borrow_from_other_context(wrong_scope):
    expected = ["router multicast", "   ipv4", "      routing"]
    keep, missing = filter_readback(wrong_scope, expected)
    assert expected[-1] in missing and expected[-1] not in keep


def test_repeated_selected_path_invalidates_evidence():
    expected = ["router multicast", "   ipv4", "      routing"]
    with pytest.raises(CampaignError):
        filter_readback("\n".join(expected + [expected[-1]]), expected)
    with pytest.raises(ValueError):
        filter_readback("", expected + [expected[-1]])


@pytest.mark.parametrize(
    "mutation", ["unscoped", "different-mode", "wrong-hierarchy", "smuggled", "network"]
)
def test_untrusted_report_fails_closed(tmp_path, mutation):
    obj = json.loads(TRIAL.read_text())
    case = obj["cases"][1]
    if mutation == "unscoped":
        case["readback"][-1] = case["readback"][-1].strip()
    if mutation == "different-mode":
        case["commands"][2]["mode"] = "interface"
    if mutation == "wrong-hierarchy":
        case["readback"].reverse()
    if mutation == "smuggled":
        case["readback"].append("private line outside plan")
    if mutation == "network":
        obj["network_mode"] = "bridge"
    p = tmp_path / "bad-report.json"
    p.write_text(json.dumps(obj))
    with pytest.raises(InvalidReport):
        validate_report(p)


def test_service_readbacks_and_rejections_are_kept_distinct():
    summary = validate_report(CAPTURES / "services/trial-1.json")
    assert [(name, status, projection) for name, status, _, _, projection in summary] == [
        ("services-rip", "passed", "roundtrip"),
        ("services-rip-passive", "cli_rejected", "unsupported"),
        ("services-qos-trust", "passed", "roundtrip"),
        ("services-qos-shape", "passed", "roundtrip"),
        ("services-console", "passed", "roundtrip"),
        ("services-ssh", "passed", "roundtrip"),
        ("services-pim-legacy", "readback_mismatch", "roundtrip"),
    ]
    assert summary[1][3] == ["passive-interface default"]
    assert summary[-1][2] == ["ip pim rp-address 192.0.2.10 239.1.0.0/16"]


@pytest.mark.parametrize("number", [1, 2, 3, 4])
def test_eos_compatibility_probes_and_mode_boundaries(number):
    path = CAPTURES / f"compat/trial-{number}.json"
    results = validate_report(path)
    assert [r[1] for r in results] == ["passed"] * 4 + [
        "prompt_mismatch" if number == 1 else "cli_rejected",
        "passed" if number == 4 else "prompt_mismatch",
    ]
    assert all(r[-1] == "roundtrip" for r in results)
    rip, pim, both, acl, match, mark = json.loads(path.read_text())["cases"]
    assert rip["commands"][3]["command"] == "network 192.0.2.7/24"
    assert "   network 192.0.2.0/24" in rip["readback"]
    flat = pim["commands"][1]["command"] + "\n"
    assert parse("eos", flat) == parse("eos", "\n".join(pim["readback"]) + "\n")
    model = parse("eos", "\n".join(both["readback"]) + "\n")
    assert model[ROOT]["multicast"]["multicast-instance"][0]["static-rp"] == [
        {"address": "192.0.2.10", "group-prefix": ["239.1.0.0/16", "239.2.0.0/16"]}
    ]
    assert len(acl["readback"]) == 2
    if number > 1:
        step = match["commands"][2]
        assert step["attempts"] == 3 and step["cli_reason"] == "unavailable_command"
    if number < 4:
        assert mark["commands"][-2]["status"] == "not_run"
    else:
        assert mark["readback"][-1] == "      set dscp 18"
        model = parse("eos", "\n".join(mark["readback"]) + "\n")
        row = model[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]
        assert row["qos-action"] == [{"kind": "set-dscp", "value": "18"}]
