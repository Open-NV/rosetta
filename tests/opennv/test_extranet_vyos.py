"""Closed-world extranet checks for an untagged VyOS Ethernet handoff."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, parse
from opennv_rosetta.cli import main
from opennv_rosetta.extranet import check_extranet

REPO = Path(__file__).parents[2]
EXAMPLE = REPO / "docs/examples/extranet-vyos"
AGREEMENT = (EXAMPLE / "agreement.json").read_text()
IOSXE = (EXAMPLE / "iosxe.cfg").read_text()
VYOS = (EXAMPLE / "vyos.set").read_text()


def test_documented_iosxe_vyos_pair_passes_and_keeps_extra_local_prefix_filtered():
    assert check_extranet(AGREEMENT, IOSXE, VYOS).passed_agreement_checks
    model = parse("vyos", VYOS)[ROOT]
    assert {row["address"] for row in model["rip"]["rip-process"][0]["rip-network"]} == {
        "192.0.2.0/30",
        "198.51.100.0/24",
        "198.19.0.0/24",
    }
    assert "198.19.0.0/24" not in {
        row["prefix"]
        for row in model["routing-policy"]["prefix-list"][1]["rule"]
        if row["action"] == "permit"
    }


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_vyos_interoperates_with_classic_and_autonomous_xe_in_either_order(profile: str):
    if profile == "ios":
        cisco = (REPO / "fixtures/devices/extranet/ios.cfg").read_text()
        agreement = {
            "left": {
                "platform": "ios",
                "interface": "GigabitEthernet0/1",
                "address": "192.0.2.1/30",
                "export": ["198.51.100.0/24"],
            },
            "right": {
                "platform": "vyos",
                "interface": "eth0",
                "address": "192.0.2.2/30",
                "export": ["203.0.113.0/24"],
            },
        }
        vyos = (
            VYOS.replace(
                "set interfaces ethernet eth2 address '198.51.100.1/24'",
                "set interfaces ethernet eth2 address '203.0.113.1/24'",
            )
            .replace(
                "set policy prefix-list PARTNER-IN rule 10 prefix '203.0.113.0/24'",
                "set policy prefix-list PARTNER-IN rule 10 prefix '198.51.100.0/24'",
            )
            .replace(
                "set policy prefix-list PARTNER-OUT rule 10 prefix '198.51.100.0/24'",
                "set policy prefix-list PARTNER-OUT rule 10 prefix '203.0.113.0/24'",
            )
            .replace(
                "set protocols rip network '198.51.100.0/24'",
                "set protocols rip network '203.0.113.0/24'",
            )
        )
        # The original IOS handoff is .1, and the generated VyOS side is .2.
        report = check_extranet(json.dumps(agreement), cisco, vyos)
        assert report.passed_agreement_checks, report.issues
        assert check_extranet(
            json.dumps({"left": agreement["right"], "right": agreement["left"]}), vyos, cisco
        ).passed_agreement_checks
        return

    agreement = json.loads(AGREEMENT)
    assert agreement["left"]["platform"] == profile
    assert check_extranet(AGREEMENT, IOSXE, VYOS).passed_agreement_checks
    assert check_extranet(
        json.dumps({"left": agreement["right"], "right": agreement["left"]}), VYOS, IOSXE
    ).passed_agreement_checks


def test_vyos_candidate_requires_terminal_exact_deny_and_agreed_permits():
    for before, after in (
        ("rule 20 action 'deny'", "rule 20 action 'permit'"),
        ("rule 20 prefix '0.0.0.0/0'", "rule 20 prefix '198.51.100.0/24'"),
        ("rule 20 le '32'", "rule 20 le '31'"),
        ("rule 10 prefix '203.0.113.0/24'", "rule 10 prefix '198.51.100.0/24'"),
        ("rule 10 prefix '198.51.100.0/24'", "rule 10 prefix '203.0.113.0/24'"),
    ):
        changed = VYOS.replace(before, after)
        report = check_extranet(AGREEMENT, IOSXE, changed)
        assert not report.passed_agreement_checks
        assert report.issues and all(issue.startswith("right-") for issue in report.issues)


@pytest.mark.parametrize(
    "change",
    [
        (
            "set interfaces ethernet eth0 address '192.0.2.2/30'",
            "set interfaces ethernet eth0 address '192.0.2.2/29'",
        ),
        (
            "set protocols rip passive-interface 'eth2'",
            "set protocols rip passive-interface 'eth0'",
        ),
        (
            "set protocols rip interface eth0 send version '2'",
            "set protocols rip interface eth0 send version '1'",
        ),
        ("set protocols rip timers update '30'", "set protocols rip timers update '4'"),
        ("set protocols rip timers timeout '180'", "set protocols rip timers timeout '2147483648'"),
        (
            "set interfaces ethernet eth0 address '192.0.2.2/30'",
            "set interfaces ethernet eth0 address '192.0.2.2/30'\nset interfaces ethernet eth0 disable",
        ),
    ],
)
def test_vyos_handoff_passive_version_timer_and_admin_drift_fail(change):
    before, after = change
    assert before in VYOS
    report = check_extranet(AGREEMENT, IOSXE, VYOS.replace(before, after))
    assert not report.passed_agreement_checks
    assert report.issues and all(issue.startswith("right-") for issue in report.issues)


@pytest.mark.parametrize(
    "edit",
    [
        lambda data: data["right"].update(vlan=410),
        lambda data: data["right"].update(interface="eth0.410"),
        lambda data: data["right"].update(interface="bond0"),
        lambda data: data["right"].update(address="192.0.2.2/29"),
    ],
)
def test_vyos_agreement_is_untagged_ethernet_only(edit):
    data = json.loads(AGREEMENT)
    edit(data)
    assert check_extranet(json.dumps(data), IOSXE, VYOS).issues == ("invalid-agreement",)


def test_vyos_checker_does_not_claim_explicit_admin_state():
    tree = parse("vyos", VYOS)[ROOT]
    for row in tree["interfaces"]["interface"]:
        assert "enabled" not in row["config"]
    assert check_extranet(AGREEMENT, IOSXE, VYOS).passed_agreement_checks


def test_cli_accepts_cisco_vyos_pair_and_never_prints_input_values(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-extranet",
            str(EXAMPLE / "agreement.json"),
            str(EXAMPLE / "iosxe.cfg"),
            str(EXAMPLE / "vyos.set"),
        ],
    )
    main()
    out, err = capsys.readouterr()
    assert not err
    assert json.loads(out)["passed_agreement_checks"] is True
    for value in ("192.0.2", "198.51.100", "GigabitEthernet", "eth0", "PARTNER-"):
        assert value not in out


def test_cli_reports_only_sanitized_issue_codes_for_vyos_mismatch(monkeypatch, capsys, tmp_path):
    bad_vyos = tmp_path / "sensitive-vyos.set"
    bad_vyos.write_text(VYOS.replace("198.51.100.0/24", "198.51.101.0/24"))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-extranet",
            str(EXAMPLE / "agreement.json"),
            str(EXAMPLE / "iosxe.cfg"),
            str(bad_vyos),
        ],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    out, err = capsys.readouterr()
    assert not err
    data = json.loads(out)
    assert data["passed_agreement_checks"] is False
    assert data["issues"] and all(issue.startswith("right-") for issue in data["issues"])
    for value in ("192.0.2", "198.51.100", "GigabitEthernet", "eth0", "PARTNER-"):
        assert value not in out


@pytest.mark.parametrize("network", ["203.0.113", "192.0.2", "198.51.100", "127.0.0"])
def test_filtered_passive_network_cannot_shadow_peers_or_transit(network):
    candidate = VYOS.replace("198.19.0.", network + ".")
    assert not check_extranet(AGREEMENT, IOSXE, candidate).passed_agreement_checks


@pytest.mark.parametrize("tagged", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("timer", "value", "unsafe"),
    [
        ("timeout", 5, "vyos"),
        ("timeout", 89, "vyos"),
        ("timeout", 90, None),
        ("timeout", 181, None),
        ("update", 10, None),
        ("update", 60, None),
        ("update", 61, "iosxe"),
        ("update", 2147483647, "iosxe"),
    ],
)
def test_compare_timer_drift_with_the_other_side(tagged, reverse, timer, value, unsafe):
    folder = EXAMPLE.with_name("extranet-vyos-tagged") if tagged else EXAMPLE
    partner = json.loads((folder / "agreement.json").read_text())
    cisco = (folder / "iosxe.cfg").read_text()
    candidate = (folder / "vyos.set").read_text()
    default = 30 if timer == "update" else 180
    changed = candidate.replace(f"timers {timer} '{default}'", f"timers {timer} '{value}'")
    left, right = (changed, cisco) if reverse else (cisco, changed)
    if reverse:
        partner = {"left": partner["right"], "right": partner["left"]}
    result = check_extranet(json.dumps(partner), left, right)
    assert not result.passed_agreement_checks
    expected = ["rip-peer-timer-mismatch"]
    if unsafe:
        receiver = "left" if partner["left"]["platform"] == unsafe else "right"
        expected.append(receiver + "-rip-timeout-too-short")
    assert result.issues == tuple(expected)


@pytest.mark.parametrize(
    ("update", "timeout", "passes"),
    [(5, 15, True), (5, 14, False), (45, 135, True), (45, 134, False), (180, 180, False)],
)
def test_matching_vyos_peer_timers_still_need_three_update_intervals(update, timeout, passes):
    data = json.loads(AGREEMENT)
    data["left"].update(platform="vyos", interface="eth0")
    right = VYOS.replace("timers update '30'", f"timers update '{update}'").replace(
        "timers timeout '180'", f"timers timeout '{timeout}'"
    )
    left = (
        right.replace("192.0.2.2/30", "192.0.2.1/30")
        .replace("198.51.100.", "SWAP.")
        .replace("203.0.113.", "198.51.100.")
        .replace("SWAP.", "203.0.113.")
        .replace("198.19.0.", "198.19.1.")
        .replace("garbage-collection '120'", "garbage-collection '60'")
    )
    result = check_extranet(json.dumps(data), left, right)
    assert result.passed_agreement_checks is passes
    assert result.issues == (
        () if passes else ("left-rip-timeout-too-short", "right-rip-timeout-too-short")
    )
