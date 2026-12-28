"""Closed-world comparison of two Ethernet partner fragments and their separate contract."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.extranet import check_extranet

REPO = Path(__file__).parents[2]
BASE = REPO / "fixtures/devices/extranet"
AGREEMENT = (BASE / "agreement.json").read_text()
LEFT = (BASE / "ios.cfg").read_text()
RIGHT = (BASE / "iosxe.cfg").read_text()


def test_real_input_and_both_round_trips_obey_independent_agreement():
    assert RIGHT == (REPO / "lab/c8000v/rip.cfg").read_text()
    assert check_extranet(AGREEMENT, LEFT, RIGHT).passed_agreement_checks
    for platform in ("ios", "iosxe"):
        data = json.loads(AGREEMENT)
        data["left"]["platform"] = data["right"]["platform"] = platform
        rendered = [translate(platform, parse(platform, text)) for text in (LEFT, RIGHT)]
        assert check_extranet(json.dumps(data), *rendered).passed_agreement_checks


def test_31_link_multiple_connected_exports_and_shared_major_network():
    data = json.loads(AGREEMENT)
    data["left"].update(address="192.0.2.0/31", export=["10.20.1.0/24", "10.20.2.0/24"])
    data["right"]["address"] = "192.0.2.1/31"
    left = LEFT.replace("192.0.2.1 255.255.255.252", "192.0.2.0 255.255.255.254")
    left = left.replace("198.51.100.", "10.20.1.").replace("network 10.20.1.0", "network 10.0.0.0")
    left = (
        """interface GigabitEthernet0/2
 ip address 10.20.2.1 255.255.255.0
 no shutdown
!
ip prefix-list SEND-LOCAL seq 10 permit 10.20.2.0/24
"""
        + left
    )
    right = RIGHT.replace("192.0.2.2 255.255.255.252", "192.0.2.1 255.255.255.254")
    right = right.replace("198.51.100.0/24", "10.20.1.0/24")
    added = "ip prefix-list PARTNER-IN seq 20 permit 10.20.2.0/24\n"
    assert check_extranet(json.dumps(data), left, added + right).passed_agreement_checks
    report = check_extranet(json.dumps(data), left, right)
    assert report.issues == ("right-import-policy-mismatch",)


@pytest.mark.parametrize(
    "before,after",
    [
        ("192.0.2.1 ", "192.0.2.2 "),
        ("255.255.255.252", "255.255.255.248"),
        ("no shutdown", "shutdown"),
        ("no shutdown", ""),
        ("198.51.100.1 ", "198.51.100.0 "),
        ("198.51.100.1 ", "198.51.100.255 "),
        ("198.51.100.1 ", "198.51.101.1 "),
        ("interface GigabitEthernet0/0", "interface Loopback1"),
        ("no passive-interface GigabitEthernet0/1", "no passive-interface GigabitEthernet0/0"),
        ("no auto-summary", "auto-summary"),
        ("no auto-summary", "default-information originate"),
        ("ip rip send version 2", "ip rip send version 1"),
        ("ip rip receive version 2", "ip rip receive version 1 2"),
        ("network 192.0.2.0", "network 192.0.3.0"),
        ("network 198.51.100.0", "network 198.51.100.0\n network 203.0.113.0"),
        ("passive-interface default", ""),
        (
            "passive-interface default",
            "passive-interface default\n no passive-interface GigabitEthernet0/0",
        ),
        ("distribute-list prefix SEND-LOCAL", "distribute-list prefix UNKNOWN"),
        ("distribute-list prefix SEND-LOCAL", "distribute-list prefix ACCEPT-REMOTE"),
        ("permit 203.0.113.0/24", "deny 203.0.113.0/24"),
        ("permit 203.0.113.0/24", "permit 203.0.113.0/24 le 32"),
        ("permit 198.51.100.0/24", "permit 0.0.0.0/0 le 32"),
        (
            "permit 198.51.100.0/24",
            "permit 198.51.100.0/24\nip prefix-list SEND-LOCAL seq 10 permit 192.0.2.0/24",
        ),
        ("router rip", "router rip\n offset-list 0 out 16"),
        ("router rip", "router rip\n unrecognized command"),
        ("router rip", "router rip\n timers basic 30 180 180 240"),
    ],
)
def test_no_one_sided_drift_passes(before, after):
    assert before in LEFT
    result = check_extranet(AGREEMENT, LEFT.replace(before, after), RIGHT)
    assert not result.passed_agreement_checks
    assert result.issues and all(issue.startswith("left-") for issue in result.issues)


def test_reciprocal_but_unagreed_prefix_changes_fail_in_both_directions():
    a, b = (s.replace("198.51.100.", "198.51.101.") for s in (LEFT, RIGHT))
    assert set(check_extranet(AGREEMENT, a, b).issues) == {
        "left-connected-export-mismatch",
        "left-export-policy-mismatch",
        "left-rip-network-selection-mismatch",
        "right-import-policy-mismatch",
    }


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "null",
        "[]",
        "{}",
        AGREEMENT.replace('"left":', '"left": {}, "left":'),
        AGREEMENT.replace("192.0.2.2/30", "192.0.2.1/30"),
        AGREEMENT.replace("192.0.2.2/30", "192.0.2.3/30"),
        AGREEMENT.replace("192.0.2.2/30", "192.0.2.2/29"),
        AGREEMENT.replace("192.0.2.2/30", "192.0.2.6/30"),
        AGREEMENT.replace("198.51.100.0/24", "198.51.100.1/24"),
        AGREEMENT.replace("198.51.100.0/24", "203.0.113.0/25"),
        AGREEMENT.replace("198.51.100.0/24", "224.0.0.0/24"),
        AGREEMENT.replace("198.51.100.0/24", "192.0.2.0/24"),
        AGREEMENT.replace("198.51.100.0/24", "0.0.0.0/0"),
        AGREEMENT.replace("198.51.100.0/24", "2001:db8::/32"),
        AGREEMENT.replace("iosxe", "iosxe_sdwan"),
        AGREEMENT.replace("GigabitEthernet1", "Tunnel1"),
        AGREEMENT.replace('"iosxe"', "null"),
        AGREEMENT.replace('"203.0.113.0/24"', "[]"),
    ],
)
def test_unsafe_or_malformed_agreement(bad):
    assert check_extranet(bad, LEFT, RIGHT).issues == ("invalid-agreement",)


@pytest.mark.parametrize("mode", ["pass", "mismatch", "invalid", "missing"])
def test_cli_reports_only_issue_codes(tmp_path, monkeypatch, capsys, mode):
    path = tmp_path / "SENSITIVE_PATH"
    if mode == "pass":
        path.write_text(LEFT)
    elif mode == "mismatch":
        path.write_text(LEFT.replace("198.51.100.0/24", "198.51.101.0/24"))
    elif mode == "invalid":
        path.write_text("unknown SENSITIVE_CONFIGURATION")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-extranet",
            str(BASE / "agreement.json"),
            str(path),
            str(BASE / "iosxe.cfg"),
        ],
    )
    if mode == "pass":
        main()
    else:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == (2 if mode == "missing" else 1)
    out, err = capsys.readouterr()
    for sensitive in ("SENSITIVE", "198.51.", "GigabitEthernet", "SEND-LOCAL", "ROSETTA-PARTNER"):
        assert sensitive not in out + err
    if mode != "missing":
        report = json.loads(out)
        assert report["passed_agreement_checks"] == (mode == "pass")


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("selector", ["10.0.0.0", "172.16.0.0", "192.0.2.0"])
def test_classic_rip_selects_whole_major_networks(profile, selector):
    source = "router rip\n version 2\n network " + selector + "\n"
    assert " network " + selector + "\n" in translate(profile, parse(profile, source))


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "selector", ["10.1.0.0", "172.16.1.0", "192.0.2.1", "127.0.0.0", "224.0.0.0", "255.255.255.255"]
)
def test_classic_rip_does_not_silently_widen_a_selector(profile, selector):
    from opennv_rosetta import ROOT, ConfigError

    source = "router rip\n version 2\n network 192.0.2.0\n"
    with pytest.raises(ConfigError):
        parse(profile, source.replace("192.0.2.0", selector))
    model = parse(profile, source)
    model[ROOT]["rip"]["rip-process"][0]["rip-network"][0]["address"] = selector
    with pytest.raises(ConfigError):
        translate(profile, model)
