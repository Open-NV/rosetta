"""Replay allowlisted cEOS observations. No guest or Docker needed in CI."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.validate_report import InvalidReport, validate_report
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.render import normalized

BASE = Path(__file__).parents[2] / "fixtures/captures/eos/campaign"
REPORTS = [json.loads(path.read_text()) for path in sorted(BASE.glob("trial-*.json"))]
PASSES = [
    (index, case)
    for index, report in enumerate(REPORTS, 1)
    for case in report["cases"]
    if case["status"] == "passed"
]


def native(lines):
    # The live reader compares indentation and section before saving a matching
    # line without whitespace. Restore only the fixed one-level campaign syntax.
    top = (
        "ip routing",
        "ipv6 prefix-list ",
        "ip prefix-list ",
        "ip community-list ",
        "ip as-path access-list ",
        "route-map ",
        "vlan ",
        "interface ",
        "vrf instance ",
        "router ospf ",
        "ip access-list ",
        "ipv6 access-list ",
    )
    return "".join(("" if line.startswith(top) else "   ") + line + "\n" for line in lines)


@pytest.mark.parametrize(
    "trial,case", [pytest.param(i, c, id=f"trial-{i}-{c['id']}") for i, c in PASSES]
)
def test_live_readbacks_preserve_semantics(trial, case):
    assert not case["missing"] and case["cli_status"] == "accepted"
    assert all(step["status"] == "accepted" for step in case["commands"])
    intended = parse("eos", native(case["expected_readback"]))
    observed = parse("eos", native(case["readback"]))
    assert normalized(intended) == normalized(observed)
    assert normalized(parse("eos", translate("eos", observed))) == normalized(observed)


def test_failure_categories_and_rejected_inline_prefix_are_preserved():
    first = {case["id"]: case for case in REPORTS[0]["cases"]}
    assert first["svi-acl-filters"]["status"] == "prompt_mismatch"
    assert first["passive-ospf-svi"]["status"] == "readback_mismatch"
    assert first["vrrp-svi"]["status"] == "readback_mismatch"
    reject = first["prefix-route-map"]
    assert reject["status"] == "cli_rejected"
    with pytest.raises(ConfigError):
        parse("eos", reject["failed_command"])
    attachment = next(c for c in REPORTS[2]["cases"] if c["id"] == "svi-acl-filters")
    assert attachment["status"] == "cli_rejected"
    assert attachment["failed_command"] == "ip access-group CAMPAIGN-ACL4 in"
    assert "ipv6 access-group CAMPAIGN-ACL6 in" in {
        step["command"] for step in attachment["commands"] if step["status"] == "not_run"
    }


def test_acl_rules_read_back_independently_of_rejected_attachment():
    trial = REPORTS[3]
    acl = next(c for c in trial["cases"] if c["id"] == "svi-acl-filters")
    assert acl["status"] == "cli_rejected"
    assert acl["failed_command"] == "ipv4 access-group CAMPAIGN-ACL4 in"
    assert acl["missing"] == [
        "ipv4 access-group CAMPAIGN-ACL4 in",
        "ipv6 access-group CAMPAIGN-ACL6 in",
    ]
    acl_lines = [line for line in acl["readback"] if not line.startswith("interface ")]
    assert len(acl_lines) == 4
    received = parse("eos", native(acl_lines))
    assert normalized(received) == normalized(parse("eos", native(acl["expected_readback"][:4])))
    assert normalized(received) == normalized(parse("eos", translate("eos", received)))


def test_evidence_counts_rejections_as_failures_even_when_other_cases_passed():
    assert [sum(c["status"] == "passed" for c in r["cases"]) for r in REPORTS] == [
        5,
        7,
        8,
        8,
        9,
        11,
        13,
    ]
    for index, trial in enumerate(REPORTS):
        assert trial["network_mode"] == "none"
        assert trial["raw_cli_output_retained"] is False
        assert trial["overall_status"] == "mismatches"
        assert len(trial["cases"]) == [9, 9, 9, 9, 13, 13, 16][index]
        for case in trial["cases"]:
            assert set(case["readback"]) <= set(case["expected_readback"])
            assert set(case["missing"]) == set(case["expected_readback"]) - set(case["readback"])


def test_split_acl_bindings_and_filter_definitions_have_independent_outcomes():
    cases = {c["id"]: c for c in REPORTS[4]["cases"]}
    assert cases["standalone-acls"]["status"] == "passed"
    for name, command in (
        ("svi-acl-filters", "ip access-group CAMPAIGN-ACL4 in"),
        ("svi-acl-ipv6", "ipv6 access-group CAMPAIGN-ACL6 in"),
        ("community-filter", "ip community-list standard CAMPAIGN-COMM permit 64512:150"),
    ):
        assert cases[name]["status"] == "cli_rejected"
        assert cases[name]["failed_command"] == command
    assert cases["as-path-filter"]["status"] == "readback_mismatch"
    assert cases["as-path-filter"]["missing"] == [
        "ip as-path access-list CAMPAIGN-AS permit _64513_"
    ]
    assert cases["as-path-filter"]["readback"] == [
        "route-map CAMPAIGN-MATCH-AS permit 10",
        "match as-path CAMPAIGN-AS",
    ]


def test_eos_filter_corrections_reach_running_config_without_masking_svi_failures():
    cases = {c["id"]: c for c in REPORTS[5]["cases"]}
    assert {key for key, c in cases.items() if c["status"] != "passed"} == {
        "svi-acl-filters",
        "svi-acl-ipv6",
    }
    for name in ("svi-acl-filters", "svi-acl-ipv6"):
        assert cases[name]["status"] == "cli_rejected"
    assert (
        "ip community-list CAMPAIGN-COMM permit 64512:150" in cases["community-filter"]["readback"]
    )
    assert (
        "ip as-path access-list CAMPAIGN-AS permit _64513_ any"
        in cases["as-path-filter"]["readback"]
    )


def test_same_inbound_acls_differ_by_interface_context():
    cases = {c["id"]: c for c in REPORTS[6]["cases"]}
    assert cases["routed-port-setup"]["status"] == "readback_mismatch"
    assert cases["routed-port-setup"]["missing"] == ["no shutdown"]
    for family, svi_id in (("ipv4", "svi-acl-filters"), ("ipv6", "svi-acl-ipv6")):
        svi = cases[svi_id]
        routed = cases["routed-port-acl-" + family]
        assert routed["status"] == "passed"
        assert routed["readback"] == ["interface Ethernet2", svi["failed_command"]]
        assert svi["readback"] == ["interface Vlan110"]
        rejected = svi["commands"][svi["failed_command_index"]]
        assert rejected["status"] == "cli_rejected"
        assert rejected["cli_reason"] == "unavailable_command"
        assert rejected["attempts"] == 3


def test_current_campaign_allowlist_rejects_unplanned_report_fields(tmp_path):
    summary = validate_report(BASE / "trial-7.json")
    assert len(summary) == 16
    assert all(row[-1] == "roundtrip" for row in summary)
    report = json.loads((BASE / "trial-7.json").read_text())
    report["cases"][0]["commands"][0]["debug"] = "unrecognized"
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report))
    with pytest.raises(InvalidReport):
        validate_report(path)
