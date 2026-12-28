"""Endpoint checks compare only declared settings and withhold all supplied values."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta.cli import main
from opennv_rosetta.ethernet_pair import check_ethernet_pair

BASE = Path(__file__).parents[2] / "fixtures/devices/ethernet"
EOS = (BASE / "eos.cfg").read_text()
IOS = (BASE / "ios.cfg").read_text()


def test_explicit_directions_and_unknowns_are_distinct():
    result = check_ethernet_pair("eos", EOS, "ios", IOS)
    assert result.passed_pair_checks
    assert set(result.compared) == {"speed-mbps", "duplex", "pause-left-to-right"}
    assert set(result.reviews) == {
        "physical-link-and-negotiated-state-unverified",
        "autonegotiation-not-explicit-on-both",
        "pause-right-to-left-incomplete",
    }


@pytest.mark.parametrize(
    ("left", "right", "code"),
    [
        (EOS, IOS.replace("speed 100", "speed 10"), "speed-mbps-mismatch"),
        (EOS, IOS.replace("duplex full", "duplex half"), "duplex-mismatch"),
        (EOS, IOS.replace("receive on", "receive off"), "pause-left-to-right-receiver-disabled"),
        (EOS.replace("no shutdown", "shutdown"), IOS, "port-administratively-disabled"),
        (EOS + "interface Ethernet2\n speed 100full\n", IOS, "invalid-or-ambiguous-endpoint"),
        (EOS, IOS + " secret REDACTME\n", "invalid-or-ambiguous-endpoint"),
        (EOS, IOS.replace("GigabitEthernet", "Serial"), "invalid-or-ambiguous-endpoint"),
    ],
)
def test_explicit_mismatch_or_ambiguous_input_fails(left, right, code):
    result = check_ethernet_pair("eos", left, "ios", right)
    assert not result.passed_pair_checks
    assert code in result.issues
    report = json.dumps(asdict(result))
    assert not any(token in report for token in ("Ethernet1", "REDACTME", "1/0/19"))


def test_explicit_selector_is_needed_to_resolve_multiple_interfaces():
    config = EOS + "interface Ethernet2\n speed 1000full\n"
    for name, passed in (
        ("Ethernet1", True),
        ("Ethernet2", False),
        ("Ethernet3", False),
        (None, False),
    ):
        result = check_ethernet_pair("eos", config, "ios", IOS, left_port=name)
        assert result.passed_pair_checks is passed


def test_auto_or_missing_speed_blocks_a_match():
    for right in (
        "set interfaces ethernet eth0 speed auto",
        "set interfaces ethernet eth0 disable-link-detect",
    ):
        result = check_ethernet_pair("eos", EOS, "vyos", right)
        assert not result.passed_pair_checks and "speed-mbps-not-explicit-on-both" in result.reviews


def test_sonic_fec_distinction_and_cross_profile_limit():
    def port(fec):
        return json.dumps({"PORT": {"Ethernet8": {"speed": "25000", "fec": fec, "autoneg": "off"}}})

    result = check_ethernet_pair("sonic", port("rs"), "sonic", port("fc"))
    assert result.issues == ("fec-mismatch",)
    peer = "interface Ethernet1/1\n negotiate auto 25000\n fec rs-ieee"
    result = check_ethernet_pair("nxos", peer, "sonic", port("rs"))
    assert result.issues == ("autonegotiation-mismatch",)
    assert "fec-compatibility-unverified" in result.reviews
    assert "fec" not in result.compared


def test_pair_cli_keeps_inputs_out_of_output(monkeypatch, capsys):
    args = [
        "rosetta",
        "check-ethernet-pair",
        "ios",
        str(BASE / "ios.cfg"),
        "eos",
        str(BASE / "eos.cfg"),
    ]
    monkeypatch.setattr(sys, "argv", args)
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["passed_pair_checks"] and "pause-right-to-left" in result["compared"]
    monkeypatch.setattr(sys, "argv", args + ["--left-port", "NOT-A-REAL-PORT"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    assert "NOT-A-REAL-PORT" not in capsys.readouterr().out
