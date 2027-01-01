"""Cisco administrative intent, negotiated directions and safe comparison output."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.cli import main
from opennv_rosetta.ethernet_pair import check_ethernet_pair

BASE = Path(__file__).resolve().parents[2] / "fixtures/devices/ethernet"
LEFT = (BASE / "ios-pause.cfg").read_text()
RIGHT = (BASE / "iosxe-pause.cfg").read_text()
LSTATUS = (BASE / "ios-pause.txt").read_text()
RSTATUS = (BASE / "iosxe-pause.txt").read_text()


def pair(left=LSTATUS, right=RSTATUS, config=LEFT):
    return check_ethernet_pair(
        "ios", config, "iosxe", RIGHT, left_flowcontrol=left, right_flowcontrol=right
    )


def test_desired_never_acts_like_forced_pause_or_proves_operational_state():
    report = pair(None, None, LEFT.replace("send desired", "send off"))
    assert report.passed_pair_checks
    assert not any(c.startswith("pause-") for c in report.compared)
    assert "pause-left-to-right-negotiation-unverified" in report.reviews
    assert "pause-right-to-left-negotiation-unverified" in report.reviews
    assert (
        "cisco-pause-negotiated-direction-review-required"
        in check_device("ios", LEFT).candidate.issues
    )
    assert pair(LSTATUS, None).passed_pair_checks
    assert "pause-left-to-right-operational" not in pair(LSTATUS, None).compared
    assert pair(config=LEFT.replace("send desired", "send on")).issues == (
        "pause-left-send-admin-mismatch",
    )


def test_two_directional_observations_and_counter_totals_remain_separate():
    report = pair()
    assert report.passed_pair_checks and not report.issues
    for direction in ("left-to-right", "right-to-left"):
        assert "pause-" + direction + "-operational" in report.compared
    assert "pause-counter-history-unverified" in report.reviews
    assert pair(LSTATUS.upper(), RSTATUS.upper()) == report
    assert pair(LSTATUS.replace("42", "1000000")) == report
    assert pair(LSTATUS + "3/9 off off off off 8 3\n") == report
    assert pair(RSTATUS, LSTATUS).issues == (
        "pause-left-invalid-observation",
        "pause-right-invalid-observation",
    )


@pytest.mark.parametrize(
    "original,change,reason",
    [
        ("desired on", "desired off", "pause-left-to-right-active-receiver-disabled"),
        ("desired on", "desired disagree", "pause-right-receive-negotiation-disagreement"),
        ("desired off", "desired on", "pause-right-to-left-active-receiver-disabled"),
        ("desired off", "off on", "pause-right-send-operational-mismatch"),
        ("desired off", "off off", "pause-right-send-admin-mismatch"),
    ],
)
def test_pause_drift_is_reported_on_the_affected_side(original, change, reason):
    result = pair(right=RSTATUS.replace(original, change))
    assert not result.passed_pair_checks and reason in result.issues


@pytest.mark.parametrize(
    "table",
    [
        "",
        "private-interface " + RSTATUS,
        RSTATUS.replace("Gi3/8", "Gi3/9"),
        RSTATUS.replace("Gi3/8", "Te3/8"),
        RSTATUS.replace("RxPause   TxPause", "TxPause   RxPause"),
        RSTATUS.replace("admin   oper", "oper   admin"),
        RSTATUS.replace("desired", "enabled"),
        RSTATUS.replace("desired off", "desired desired"),
        RSTATUS.replace("38", "-1"),
        RSTATUS.replace("38", str(2**64)),
        RSTATUS + "Gi3/8 desired off desired on 1 1\n",
        RSTATUS + "private-interface\n",
    ],
)
def test_invalid_or_misbound_evidence_cannot_pass_or_echo(table):
    result = pair(right=table)
    assert not result.passed_pair_checks
    assert "pause-right-invalid-observation" in result.issues
    assert "private-interface" not in json.dumps(asdict(result))


def test_manager_spaced_and_compact_gigabit_headers_refer_to_same_port():
    source = "interface GigabitEthernet 1\n no negotiation\n"
    model = parse("iosxe_sdwan", source)
    assert model == parse("iosxe_sdwan", "interface GigabitEthernet1\n no negotiation auto\n")
    assert translate("iosxe_sdwan", model).splitlines()[:2] == [
        "interface GigabitEthernet1",
        " no negotiation auto",
    ]
    assert (
        "managed-gigabit-pause-advertisement-and-partner-review-required"
        in check_device("iosxe_sdwan", source).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", source + "interface GigabitEthernet1\n negotiation auto\n")
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "interface TenGigabitEthernet0/0/1\n no negotiation\n")
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", source + " port-settings speed 1000\n")
    assert (
        "pause-left-invalid-observation"
        in check_ethernet_pair(
            "iosxe_sdwan", source, "iosxe", RIGHT, left_flowcontrol=LSTATUS
        ).issues
    )


@pytest.mark.parametrize("profile,interface", [("eos", "Ethernet1"), ("nxos", "Ethernet1/1")])
def test_desired_cannot_be_injected_into_another_platform(profile, interface):
    native = f"interface {interface}\n flowcontrol receive on\n"
    model = parse(profile, native)
    model[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]["receive-pause"] = "desired"
    with pytest.raises(ConfigError):
        validate(model)
    with pytest.raises(ConfigError):
        parse(profile, native.replace("receive on", "receive desired"))


def test_cli_compares_saved_outputs_without_echoing_names_or_counts(monkeypatch, capsys, tmp_path):
    right = tmp_path / "right.txt"
    args = [
        "rosetta",
        "check-ethernet-pair",
        "ios",
        str(BASE / "ios-pause.cfg"),
        "iosxe",
        str(BASE / "iosxe-pause.cfg"),
        "--left-flowcontrol",
        str(BASE / "ios-pause.txt"),
        "--right-flowcontrol",
        str(right),
    ]
    monkeypatch.setattr(sys, "argv", args)
    right.write_text(RSTATUS)
    main()
    saved = capsys.readouterr().out
    assert json.loads(saved)["passed_pair_checks"]
    assert "Gi3/8" not in saved and "38" not in saved
    right.write_text(RSTATUS.replace("Gi3/8", "private-interface"))
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 1
    output = capsys.readouterr()
    assert "private-interface" not in output.out + output.err
    assert "pause-right-invalid-observation" in json.loads(output.out)["issues"]
