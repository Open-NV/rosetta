"""Offline checks for the local EOS mirror and management syntax campaign."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
CAMPAIGN_DIR = ROOT / "lab" / "eos" / "campaign"
sys.path.insert(0, str(CAMPAIGN_DIR))

import run as campaign  # noqa: E402

CASE_SET = "eos-mirror-security-v1"


def _cases():
    return campaign.get_case_set(CASE_SET)[1]


def test_fixed_manifest_has_only_the_three_scoped_cases():
    case_set_id, cases, markers = campaign.get_case_set(CASE_SET)
    assert case_set_id == CASE_SET
    assert {case["id"] for case in cases} == {
        "local-span-readback",
        "https-client-certificate-shutdown",
        "isis-connected-redistribution-filter",
    }
    assert markers
    campaign.validate_cases(cases)
    assert all(case["source"].startswith("https://www.arista.com/") for case in cases)
    assert all(case["assumption"] for case in cases)


def test_local_span_is_local_and_readback_checks_exact_session_scope():
    case = next(row for row in _cases() if row["id"] == "local-span-readback")
    assert case["expected"] == [
        "monitor session EOS-MIRROR-LAB source ethernet 1 rx",
        "monitor session EOS-MIRROR-LAB destination ethernet 2",
    ]
    assert not any("tunnel" in step["command"] for step in case["steps"])
    assert campaign.filter_readback("\n".join(case["expected"]), case["expected"]) == (
        case["expected"],
        [],
    )
    assert campaign.filter_readback(
        "monitor session OTHER source ethernet 1 rx\n"
        "monitor session EOS-MIRROR-LAB destination ethernet 2\n",
        case["expected"],
    )[1] == [case["expected"][0]]


def test_https_client_certificate_case_keeps_api_shutdown():
    case = next(row for row in _cases() if row["id"] == "https-client-certificate-shutdown")
    assert case["expected"] == [
        "management api http-commands",
        "   protocol https certificate",
        "   shutdown",
    ]
    commands = [step["command"] for step in case["steps"]]
    assert "protocol https" not in commands
    assert "no shutdown" not in commands
    assert commands[-1] == "shutdown"
    correct = "management api http-commands\n   protocol https certificate\n   shutdown\n"
    assert campaign.filter_readback(correct, case["expected"]) == (case["expected"], [])
    wrong = (
        "management api http-commands\n"
        "   protocol https certificate\n"
        "management api http-commands\n"
        "   shutdown\n"
    )
    with pytest.raises(campaign.CampaignError):
        campaign.filter_readback(wrong, case["expected"])


def test_isis_redistribution_has_a_route_map_and_no_enabled_interface():
    case = next(row for row in _cases() if row["id"] == "isis-connected-redistribution-filter")
    assert "   redistribute connected route-map EOS-MIRROR-ISIS" in case["expected"]
    assert "interface Loopback200" in case["expected"]
    assert not any("isis enable" in step["command"].lower() for step in case["steps"])
    assert campaign.filter_readback("\n".join(case["expected"]), case["expected"]) == (
        case["expected"],
        [],
    )
    wrong_parent = (
        "\n".join(
            line for line in case["expected"] if "redistribute connected route-map" not in line
        )
        + "\nrouter isis OTHER\n   redistribute connected route-map EOS-MIRROR-ISIS\n"
    )
    assert campaign.filter_readback(wrong_parent, case["expected"])[1] == [
        "   redistribute connected route-map EOS-MIRROR-ISIS"
    ]


def test_runner_prompt_modes_and_shell_dispatch_are_fixed():
    assert campaign.prompt_matches("ROSETTA", "ROSETTA(config-mgmt-api-http-cmds)#", "mgmt-api")
    assert campaign.prompt_matches("ROSETTA", "ROSETTA(config-router-isis-EOS-ISIS-LAB)#", "isis")
    assert not campaign.prompt_matches("ROSETTA", "ROSETTA(config)#", "mgmt-api")
    script = (ROOT / "lab" / "eos" / "run.sh").read_text(encoding="utf-8")
    assert "campaign-mirror-security) start_container campaign-mirror-security ;;" in script
    assert "eos-mirror-security-v1" in campaign.get_case_set(CASE_SET)[0]


def test_mismatched_https_parent_is_not_accepted_as_scoped_readback():
    case = next(row for row in _cases() if row["id"] == "https-client-certificate-shutdown")
    wrong = (
        "management api http-commands\n"
        "   protocol https certificate\n"
        "management http-server\n"
        "   shutdown\n"
    )
    actual, missing = campaign.filter_readback(wrong, case["expected"])
    assert actual == case["expected"][:2]
    assert missing == case["expected"][2:]


def test_manifest_has_no_duplicate_steps_or_unsafe_activation():
    for case in _cases():
        commands = [step["command"] for step in case["steps"]]
        non_navigation = [command for command in commands if command != "exit"]
        assert len(non_navigation) == len(set(non_navigation))
        assert not any(command == "no shutdown" for command in commands)
        assert not any(
            command.startswith("protocol https ") and command != "protocol https certificate"
            for command in commands
        )


@pytest.mark.parametrize("case", _cases(), ids=lambda case: case["id"])
def test_each_scoped_readback_has_a_typed_projection(case):
    from opennv_rosetta import check_device, parse, translate

    source = "\n".join(case["expected"]) + "\n"
    data = parse("eos", source)
    assert data == parse("eos", translate("eos", data))
    checks = check_device("eos", source, readback=source)
    assert checks.candidate.round_trip
    assert checks.candidate.issues and not checks.passed_offline_checks


def test_management_api_keeps_explicit_disabled_and_enabled_states_distinct():
    from opennv_rosetta import check_device, parse, translate
    from opennv_rosetta.model import ROOT, ConfigError

    base = "management api http-commands\n   protocol https certificate\n"
    for command, state in (("shutdown", False), ("no shutdown", True)):
        source = base + "   " + command + "\n"
        data = parse("eos", source)
        assert data[ROOT]["trust-profiles"]["http-commands"]["enabled"] is state
        assert source == translate("eos", data)
        assert (
            "management-api-exposure-review-required"
            in check_device("eos", source).candidate.issues
        ) is state
    assert "enabled" not in parse("eos", base)[ROOT]["trust-profiles"]["http-commands"]
    with pytest.raises(ConfigError):
        parse("eos", base + "   shutdown\n   no shutdown\n")


def test_partial_trial_cannot_be_confused_with_a_running_configuration():
    import json

    from lab.eos.campaign.validate_report import InvalidReport, validate_report

    path = ROOT / "fixtures/captures/eos/mirror-security/trial-1.json"
    data = json.loads(path.read_text())
    with pytest.raises(InvalidReport):
        validate_report(path)
    assert data["case_set_id"] == CASE_SET
    assert data["outcome"] == "incomplete"
    assert data["readback"] == "not-attempted"
    assert data["skipped"] == [_cases()[2]["id"]]
    expected = []
    for case, statuses in zip(
        _cases()[:2],
        [["accepted"] * 4, ["accepted", "accepted", "prompt_timeout", "not_run", "prompt_timeout"]],
        strict=True,
    ):
        commands = [s["command"] for s in case["steps"]] + ["end"]
        expected.extend(
            {"case": case["id"], "command": cmd, "status": state}
            for cmd, state in zip(commands, statuses, strict=True)
        )
    assert data["steps"] == expected


def test_routing_retry_preserves_the_non_https_case_plans():
    plan, cases, markers = campaign.get_case_set("eos-mirror-routing-v1")
    assert plan == "eos-mirror-routing-v1"
    assert cases == [_cases()[0], _cases()[2]]
    assert markers == campaign.get_case_set(CASE_SET)[2]
    assert (
        "campaign-mirror-routing) start_container campaign-mirror-routing ;;"
        in (ROOT / "lab/eos/run.sh").read_text()
    )


@pytest.mark.parametrize("failed", ["shutdown", "protocol https certificate"])
def test_disabled_https_probe_sends_nothing_after_unknown_prompt(monkeypatch, tmp_path, failed):
    steps = []

    class Fake:
        last_attempts = 1

        def __init__(self, *args):
            pass

        def close(self):
            pass

        def command(self, command, mode, **kwargs):
            steps.append(command)
            if command == failed:
                raise campaign.StepError("prompt_timeout")
            return ""

    monkeypatch.setattr(campaign, "verify_owned_container", lambda *_: None)
    monkeypatch.setattr(campaign, "CampaignCli", Fake)
    monkeypatch.setattr(campaign, "save_report", lambda *_: tmp_path / "report")
    assert campaign.run_campaign("unused", "eos-https-disabled-v1")[0] != 0
    assert steps[-1] == failed
    assert "shutdown" in steps and "no shutdown" not in steps and "end" not in steps
    if failed == "shutdown":
        assert "protocol https certificate" not in steps


def test_separate_isis_success_and_span_mismatch_remain_replayable():
    import json

    from lab.eos.campaign.validate_report import validate_report
    from opennv_rosetta import parse, translate

    trial = ROOT / "fixtures/captures/eos/mirror-security/routing-trial-1.json"
    summary = validate_report(trial)
    old = campaign.get_case_set("eos-mirror-routing-v1")[1][0]
    assert summary[0] == (
        "local-span-readback",
        "readback_mismatch",
        old["expected"],
        [],
        "roundtrip",
    )
    assert summary[1] == ("isis-connected-redistribution-filter", "passed", [], [], "roundtrip")
    first, second = json.loads(trial.read_text())["cases"]
    assert first["readback"] == []
    assert first["cli_status"] == "accepted"
    assert len(second["readback"]) == 9
    actual = parse("eos", "\n".join(second["readback"]) + "\n")
    assert parse("eos", translate("eos", actual)) == actual
    new = campaign.get_case_set("eos-span-compact-v1")[1][0]
    assert new["steps"] == old["steps"]
    assert new["expected"] != old["expected"]
    assert parse("eos", "\n".join(new["expected"]) + "\n") == parse(
        "eos", "\n".join(old["expected"]) + "\n"
    )


def test_same_span_commands_match_compact_running_port_names():
    import json

    from lab.eos.campaign.validate_report import validate_report
    from opennv_rosetta import parse

    trial = ROOT / "fixtures/captures/eos/mirror-security/span-trial-1.json"
    assert validate_report(trial) == [("local-span-readback", "passed", [], [], "roundtrip")]
    (case,) = json.loads(trial.read_text())["cases"]
    old = campaign.get_case_set("eos-mirror-routing-v1")[1][0]
    expected = "\n".join(old["expected"]) + "\n"
    actual = "\n".join(case["readback"]) + "\n"
    assert len(case["readback"]) == 2 and expected != actual
    assert parse("eos", expected) == parse("eos", actual)


def test_https_disabled_guest_stopped_after_certificate_prompt_timeout():
    import json

    from lab.eos.campaign.validate_report import InvalidReport, validate_report

    path = ROOT / "fixtures/captures/eos/mirror-security/https-disabled-trial-1.json"
    record = json.loads(path.read_text())
    with pytest.raises(InvalidReport):
        validate_report(path)
    assert record["case_set_id"] == "eos-https-disabled-v1"
    (case,) = campaign.get_case_set(record["case_set_id"])[1]
    assert record["outcome"] == "incomplete" and record["readback"] == "not-attempted"
    assert record["steps"] == [
        dict(case=case["id"], command=step["command"], status=status)
        for step, status in zip(
            case["steps"][:4], ["accepted"] * 3 + ["prompt_timeout"], strict=True
        )
    ]
    assert record["steps"][2]["command"] == "shutdown"
    assert record["steps"][3]["command"] == "protocol https certificate"
