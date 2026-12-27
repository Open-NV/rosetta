from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
CAMPAIGN_DIR = ROOT / "lab" / "eos" / "campaign"
sys.path.insert(0, str(CAMPAIGN_DIR))

import run as campaign  # noqa: E402
from validate_report import InvalidReport, validate_report  # noqa: E402

CASE_SET_ID = "eos-routing-native-v1"


def test_routing_case_set_is_fixed_and_has_distinct_feature_cases():
    case_set_id, cases, markers = campaign.get_case_set(CASE_SET_ID)
    assert case_set_id == CASE_SET_ID
    assert {case["id"] for case in cases} == {
        "bfd-loopback-intervals",
        "isis-passive-loopback",
        "nat44-profile-definition",
    }
    assert set(markers) == {
        "EOS-ISIS-LAB",
        "EOS-NAT44-LAB",
        "EOS-NAT44-SOURCES",
        "interface Loopback30",
        "interface Loopback31",
    }
    campaign.validate_cases(cases)
    assert len({case["id"] for case in campaign.CASES}) == len(campaign.CASES)
    assert not ({case["id"] for case in cases} & {case["id"] for case in campaign.CASES})
    for case in cases:
        assert case["source"].startswith("https://www.arista.com/")
        assert case["assumption"]
        assert all(
            "$" not in step["command"] and ";" not in step["command"] for step in case["steps"]
        )


def test_fixed_case_set_selection_rejects_unknown_names():
    with pytest.raises(ValueError, match="unknown fixed"):
        campaign.get_case_set("../../anything")


@pytest.mark.parametrize(
    "config,expected",
    [
        ("hostname CEOS\n", None),
        ("router isis OTHER\n", "pre-existing IS-IS configuration"),
        ("ip nat profile EOS-NAT44-LAB\n", "pre-existing routing campaign object"),
        ("interface Loopback31\n", "pre-existing routing campaign object"),
    ],
)
def test_routing_preflight_rejects_collision(config, expected):
    _, _, markers = campaign.get_case_set(CASE_SET_ID)
    assert campaign.initial_config_conflict(config, markers) == expected


def test_expected_readback_is_scoped_and_wrong_parent_is_rejected():
    _, cases, _ = campaign.get_case_set(CASE_SET_ID)
    case = next(row for row in cases if row["id"] == "bfd-loopback-intervals")
    valid = "interface Loopback30\n bfd interval 200 min-rx 250 multiplier 5\n"
    actual, missing = campaign.filter_readback(valid, case["expected"])
    assert actual == case["expected"]
    assert missing == []

    wrong = "interface Loopback31\n bfd interval 200 min-rx 250 multiplier 5\n"
    actual, missing = campaign.filter_readback(wrong, case["expected"])
    assert actual == []
    assert missing == case["expected"]


def test_isis_and_nat_readbacks_reject_children_under_other_parents():
    _, cases, _ = campaign.get_case_set(CASE_SET_ID)
    isis = next(row for row in cases if row["id"] == "isis-passive-loopback")
    wrong_isis_parent = """router isis EOS-ISIS-LAB
 net 49.0001.1920.0000.0031.00
 is-type level-2
interface Loopback32
 ip address 192.0.2.31/32
 isis enable EOS-ISIS-LAB
 isis passive
"""
    actual, missing = campaign.filter_readback(wrong_isis_parent, isis["expected"])
    assert actual == isis["expected"][:3]
    assert missing == isis["expected"][3:]

    nat = next(row for row in cases if row["id"] == "nat44-profile-definition")
    wrong_nat_parent = """ip access-list EOS-NAT44-SOURCES
 10 permit ip 192.0.2.0/24 any
ip nat profile EOS-NAT44-OTHER
 ip nat source dynamic access-list EOS-NAT44-SOURCES overload
"""
    actual, missing = campaign.filter_readback(wrong_nat_parent, nat["expected"])
    assert actual == nat["expected"][:2]
    assert missing == nat["expected"][2:]


def _passing_report() -> dict:
    case_set_id, cases, _ = campaign.get_case_set(CASE_SET_ID)
    records = []
    for case in cases:
        record = campaign.new_case_report(case)
        record["commands"].append(
            {
                "index": len(record["commands"]),
                "command": "end",
                "mode": "exec",
                "status": "not_run",
                "attempts": 0,
            }
        )
        for command in record["commands"]:
            command["status"] = "accepted"
            command["attempts"] = 1
        record["cli_status"] = "accepted"
        record["readback"] = list(case["expected"])
        record["missing"] = []
        record["status"] = "passed"
        records.append(record)
    return {
        "container_name": campaign.LAB_NAME,
        "network_mode": "none",
        "case_set_id": case_set_id,
        "campaign_deadline_seconds": campaign.RUN_DEADLINE_SECONDS,
        "cases": records,
        "raw_cli_output_retained": False,
        "overall_status": "passed",
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
    }


def test_validator_accepts_only_exact_synthetic_case_set_report(tmp_path):
    import json

    path = tmp_path / "routing-report.json"
    report = _passing_report()
    path.write_text(json.dumps(report), encoding="utf-8")
    summary = validate_report(path)
    assert [row[0] for row in summary] == [
        "bfd-loopback-intervals",
        "isis-passive-loopback",
        "nat44-profile-definition",
    ]
    typed = {row[0]: row[4] for row in summary}
    assert typed["nat44-profile-definition"] == "roundtrip"
    assert typed["bfd-loopback-intervals"] == "roundtrip"
    assert typed["isis-passive-loopback"] == "roundtrip"

    report["cases"][0]["expected_readback"] = ["interface Ethernet4"]
    path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(InvalidReport):
        validate_report(path)


@pytest.mark.parametrize("index", [0, 1, 2, -1])
def test_skipped_commands_cannot_be_presented_as_success(tmp_path, index):
    import json

    path = tmp_path / "trial.json"
    report = _passing_report()
    report["cases"][0]["commands"][index].update(status="not_run", attempts=0)
    path.write_text(json.dumps(report))
    with pytest.raises(InvalidReport):
        validate_report(path)


def test_nested_isis_lines_do_not_satisfy_process_expectations():
    config = "router isis LAB\n   address-family ipv4 unicast\n      is-type level-2\n"
    actual, missing = campaign.filter_readback(config, ["router isis LAB", "is-type level-2"])
    assert actual == ["router isis LAB"]
    assert missing == ["is-type level-2"]


def test_native_isis_modes_are_distinct():
    assert campaign.prompt_matches("leaf", "leaf(config-router-isis)#", "isis")
    assert campaign.prompt_matches("leaf", "leaf(config-router-isis-af)#", "isis-af")
    assert not campaign.prompt_matches("leaf", "leaf(config-router-isis-af)#", "isis")
    assert not campaign.prompt_matches("leaf", "leaf(config-router-isis)#", "isis-af")


@pytest.mark.parametrize(
    "prompt,family,has_target",
    [
        ("leaf(config-nat-profile-EOS-NAT44-LAB)#", "target_nat_profile", True),
        ("leaf(config-ip-nat-profile-EOS-NAT44-LAB)#", "target_nat_profile", True),
        ("leaf(config)#", "global_config", False),
        ("leaf(config-router-bgp)#", "other_config", False),
        ("leaf#", "privileged_exec", False),
        ("unexpected", "other", False),
    ],
)
def test_nat_prompt_diagnostics_are_bounded(prompt, family, has_target):
    assert campaign.nat_prompt_classification("leaf", prompt) == (family, has_target)


def test_nat_acceptance_requires_the_named_profile_prompt():
    assert campaign.prompt_matches("leaf", "leaf(config-nat-profile-EOS-NAT44-LAB)#", "nat")
    assert campaign.prompt_matches("leaf", "leaf(config-ip-nat-profile-EOS-NAT44-LAB)#", "nat")
    assert not campaign.prompt_matches("leaf", "leaf(config-nat-profile)#", "nat")
    assert not campaign.prompt_matches("leaf", "leaf(config-nat-profile-OTHER)#", "nat")


def test_nat_cli_rejection_at_global_config_is_classified_without_accepting_prompt(monkeypatch):
    class FakePty:
        master = 123

        def wait_prompt(self, timeout):
            return "leaf(config)#", "% Invalid input\nleaf(config)#"

    cli = campaign.CampaignCli.__new__(campaign.CampaignCli)
    cli.pty = FakePty()
    cli.deadline = campaign.time.monotonic() + 10
    cli.hostname = "leaf"
    cli.last_attempts = 0
    monkeypatch.setattr(campaign.os, "write", lambda fd, payload: len(payload))

    with pytest.raises(campaign.StepError) as excinfo:
        cli.command("ip nat profile EOS-NAT44-LAB", "nat", retries=0)

    error = excinfo.value
    assert error.category == "cli_rejected"
    assert error.reason == "invalid_input"
    assert error.prompt_family == "global_config"
    assert error.prompt_has_target is False


def test_nat_unrecognized_prompt_remains_failure_with_only_bounded_classification(monkeypatch):
    class FakePty:
        master = 123

        def wait_prompt(self, timeout):
            return "leaf(config-other-EOS-NAT44-LAB)#", "leaf(config-other-EOS-NAT44-LAB)#"

    cli = campaign.CampaignCli.__new__(campaign.CampaignCli)
    cli.pty = FakePty()
    cli.deadline = campaign.time.monotonic() + 10
    cli.hostname = "leaf"
    cli.last_attempts = 0
    monkeypatch.setattr(campaign.os, "write", lambda fd, payload: len(payload))

    with pytest.raises(campaign.StepError) as excinfo:
        cli.command("ip nat profile EOS-NAT44-LAB", "nat", retries=0)

    error = excinfo.value
    assert error.category == "unexpected_prompt"
    assert error.prompt_family == "other_config"
    assert error.prompt_has_target is True


def test_report_validator_accepts_value_free_nat_prompt_classification(tmp_path):
    import json

    report = _passing_report()
    nat = next(row for row in report["cases"] if row["id"] == "nat44-profile-definition")
    failed_index = 4
    nat["commands"][failed_index].update(
        status="cli_rejected", attempts=1, cli_reason="invalid_input"
    )
    nat["commands"][failed_index + 1].update(status="not_run", attempts=0)
    nat.update(
        cli_status="cli_rejected",
        status="cli_rejected",
        readback=nat["expected_readback"][:2],
        missing=nat["expected_readback"][2:],
        failed_command_index=failed_index,
        failed_command=nat["commands"][failed_index]["command"],
        failure_category="cli_rejected",
        prompt_family="global_config",
        prompt_has_target=False,
    )
    report["overall_status"] = "mismatches"
    path = tmp_path / "nat-profile-rejection.json"
    path.write_text(json.dumps(report), encoding="utf-8")

    summary = validate_report(path)
    nat_summary = next(row for row in summary if row[0] == "nat44-profile-definition")
    assert nat_summary[1] == "cli_rejected"

    for family, has_target in [
        ("unexpected private prompt", False),
        ("global_config", True),
        ("target_nat_profile", True),
        ("privileged_exec", False),
        ("other_config", False),
        ("global_config", 0),
    ]:
        nat.update(prompt_family=family, prompt_has_target=has_target)
        path.write_text(json.dumps(report), encoding="utf-8")
        with pytest.raises(InvalidReport):
            validate_report(path)
