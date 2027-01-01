"""Pause observations must be tied to the selected port, direction and sample interval."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device
from opennv_rosetta.cisco_pause import read_snapshot, read_table
from opennv_rosetta.cli import main
from opennv_rosetta.ethernet_pair import check_ethernet_pair

BASE = Path(__file__).resolve().parents[2] / "fixtures/devices/ethernet"
LEFT = (BASE / "ios-pause.cfg").read_text()
RIGHT = (BASE / "iosxe-pause.cfg").read_text()
AFTER = (BASE / "ios-pause.txt").read_text()
OTHER = (BASE / "iosxe-pause.txt").read_text()
BEFORE = (BASE / "ios-pause-before.txt").read_text()
PRIOR = (BASE / "iosxe-pause-before.txt").read_text()
ELEMENTS = {
    "left_flowcontrol": AFTER,
    "right_flowcontrol": OTHER,
    "left_flowcontrol_before": BEFORE,
    "right_flowcontrol_before": PRIOR,
}


def pair(**overrides):
    return check_ethernet_pair("ios", LEFT, "iosxe", RIGHT, **{**ELEMENTS, **overrides})


def test_compare_changes_not_totals_and_keep_zero_activity_distinct():
    report = pair()
    assert report.passed_pair_checks
    assert "pause-left-to-right-matching-increase" in report.compared
    assert "pause-right-to-left-no-frames-observed" in report.reviews
    assert "pause-right-to-left-matching-increase" not in report.compared
    assert "pause-counter-history-unverified" not in report.reviews
    assert "pause-sampling-window-and-traffic-response-unverified" in report.reviews
    assert "42" not in json.dumps(asdict(report))
    assert pair(left_flowcontrol_before=AFTER, right_flowcontrol_before=OTHER).passed_pair_checks


@pytest.mark.parametrize(
    ("override", "reason"),
    [
        ({"left_flowcontrol": None}, "incomplete-sample-set"),
        ({"left_flowcontrol_before": None}, "incomplete-sample-set"),
        ({"left_flowcontrol_before": BEFORE.replace("3/7", "3/9")}, "left-invalid-baseline"),
        ({"right_flowcontrol_before": "secret note"}, "right-invalid-baseline"),
        ({"left_flowcontrol_before": BEFORE.replace("38", "43")}, "left-counter-discontinuity"),
        (
            {"left_flowcontrol_before": BEFORE.replace("desired on", "desired off")},
            "left-modes-changed",
        ),
        ({"left_flowcontrol_before": BEFORE.replace("desired on", "on on")}, "left-modes-changed"),
        ({"right_flowcontrol": OTHER.replace("38", "39")}, "left-to-right-counter-mismatch"),
        ({"right_flowcontrol": OTHER.replace("38", "34")}, "left-to-right-counter-mismatch"),
        (
            {"right_flowcontrol": OTHER.replace("38        0", "38        1")},
            "right-transmits-while-disabled",
        ),
    ],
)
def test_reject_incomplete_or_ambiguous_intervals(override, reason):
    report = pair(**override)
    assert not report.passed_pair_checks
    assert "pause-" + reason in report.issues
    assert "secret note" not in json.dumps(asdict(report))


def test_10g_qualified_rows_do_not_bind_to_gigabit_interfaces():
    table = OTHER + "Te3/8 off off on off 19 4\n"
    row = read_snapshot("iosxe", "TenGigabitEthernet3/8", table)
    assert row.modes == {"send": (False, "off"), "receive": (True, "off")}
    assert row.received == 19 and row.sent == 4
    assert read_table("iosxe", "GigabitEthernet3/8", table)["send"] == ("desired", "off")
    for bad in (table + "Te3/8 off off on off 0 0\n", table.replace("Te3/8 off", "Te3/8 desired")):
        with pytest.raises(ConfigError):
            read_snapshot("iosxe", "TenGigabitEthernet3/8", bad)


def test_classic_two_column_display_cannot_prove_operating_state_or_supply_counters():
    compact = "Interface Send Receive\nGi3/7 desired desired\nTe3/8 ON OFF\n"
    report = pair(
        left_flowcontrol=compact, left_flowcontrol_before=None, right_flowcontrol_before=None
    )
    assert report.passed_pair_checks
    assert "pause-left-send-admin" in report.compared
    assert "pause-left-send-operation-unverified" in report.reviews
    assert "pause-left-to-right-operational" not in report.compared
    assert read_snapshot("ios", "TenGigabitEthernet3/8", compact).modes["send"] == (True, None)
    assert "pause-left-counters-unavailable" in pair(left_flowcontrol=compact).issues
    with pytest.raises(ConfigError):
        read_snapshot("ios", "TenGigabitEthernet3/7", compact)
    with pytest.raises(ConfigError):
        read_snapshot("ios", "GigabitEthernet3/7", compact.replace("Te3/8", "Gi3/7"))


def test_10g_pair_flags_a_different_operating_state_and_does_not_infer_rate():
    left = (BASE / "ios-10g-pause.cfg").read_text()
    right = (BASE / "iosxe-10g-pause.cfg").read_text()
    for profile, text in (("ios", left), ("iosxe", right)):
        assert (
            "catalyst-10g-pause-module-and-traffic-review-required"
            in check_device(profile, text).candidate.issues
        )
    result = check_ethernet_pair(
        "ios",
        left,
        "iosxe",
        right,
        left_flowcontrol=AFTER.replace(
            "3/7    desired on         desired off", "1/2   on on    on on"
        ),
        right_flowcontrol=OTHER.replace(
            "Gi3/8  desired off        desired on", "Te1/2 on on on off"
        ),
    )
    assert "pause-right-receive-operational-mismatch" in result.issues
    assert "pause-left-to-right-active-receiver-disabled" in result.issues
    assert "speed-mbps-not-explicit-on-both" in result.reviews
    assert not result.passed_pair_checks


def test_interval_command_takes_four_files_and_never_echoes_them(monkeypatch, capsys, tmp_path):
    args = [
        "rosetta",
        "check-ethernet-pair",
        "ios",
        str(BASE / "ios-pause.cfg"),
        "iosxe",
        str(BASE / "iosxe-pause.cfg"),
    ]
    for name, text in ELEMENTS.items():
        path = tmp_path / name
        path.write_text(text)
        args += ["--" + name.replace("_", "-"), str(path)]
    monkeypatch.setattr(sys, "argv", args)
    main()
    report = capsys.readouterr().out
    assert json.loads(report)["passed_pair_checks"]
    assert "3/7" not in report and "Gi3/8" not in report
    (tmp_path / "left_flowcontrol_before").write_text("not-a-real-port")
    with pytest.raises(SystemExit) as fail:
        main()
    assert fail.value.code == 1
    captured = capsys.readouterr()
    assert "not-a-real-port" not in captured.out + captured.err
