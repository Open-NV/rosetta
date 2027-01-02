"""Offline audit must never expose capture filters or change-session names."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse
from opennv_rosetta.capture_plan import parse_capture_plan
from opennv_rosetta.change_marker import parse_change_marker
from opennv_rosetta.cli import main
from opennv_rosetta.operation_audit import MAX_INPUT, audit_operation
from tools.case_review import CAPTURE_PLANS, CHANGE_MARKERS


@pytest.mark.parametrize("profile,identifier", sorted(CAPTURE_PLANS | CHANGE_MARKERS))
def test_operations_remain_separate_from_startup_configuration(
    profile, identifier, tmp_path, monkeypatch, capsys
):
    cases = Path(__file__).parents[2] / "fixtures/research" / f"{profile}.json"
    source = next(
        case["native"] for case in json.loads(cases.read_bytes()) if case["id"] == identifier
    )
    path = tmp_path / "PRIVATE_LOCATION"
    path.write_text(source)
    kind = "capture-setup" if (profile, identifier) in CAPTURE_PLANS else "change-marker"
    with pytest.raises(ConfigError):
        parse(profile, source)
    models = json.loads((cases.parents[1] / "operation-models.json").read_bytes())
    assert set(models) == {case_id for _, case_id in CAPTURE_PLANS | CHANGE_MARKERS}
    parser = parse_capture_plan if kind == "capture-setup" else parse_change_marker
    assert parser(profile, source) == models[identifier]
    result = audit_operation(kind, profile, source)
    assert set(result) == {"platform", "kind", "deployment_blocked", "review_reasons", "round_trip"}
    assert result["kind"] == kind and result["platform"] == profile
    assert result["deployment_blocked"] is True and result["round_trip"] is True
    assert result["review_reasons"]
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-operation", kind, profile, str(path)])
    main()
    out, err = capsys.readouterr()
    assert not err and json.loads(out) == result
    assert "PRIVATE_LOCATION" not in out


@pytest.mark.parametrize(
    "kind,profile,text",
    [
        ("change-marker", "eos", b"configure session commit\n"),
        ("change-marker", "nxos", b"checkpoint file PRIVATE_IDENTIFIER\n"),
        ("change-marker", "nxos", b"\xffPRIVATE_IDENTIFIER"),
        ("capture-setup", "iosxe", b"monitor capture PRIVATE_IDENTIFIER start\n"),
        ("capture-setup", "iosxe_sdwan", b"monitor capture PRIVATE_IDENTIFIER export\n"),
        ("capture-setup", "ios", b"!" * (MAX_INPUT + 1)),
        ("capture-setup", "nxos", None),
    ],
)
def test_rejection_diagnostics_omit_input_and_location(
    kind, profile, text, monkeypatch, tmp_path, capsys
):
    path = tmp_path / "PRIVATE_LOCATION"
    if text is not None:
        path.write_bytes(text)
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-operation", kind, profile, str(path)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert "Cannot read or validate the offline declaration" in err
    assert "PRIVATE" not in err


def test_capture_setup_audit_round_trips_multiple_named_filtered_points():
    source = """monitor capture IN1 interface GigabitEthernet 1 in
monitor capture IN1 match ipv4 host 192.0.2.53 host 198.51.100.10
monitor capture IN1 buffer circular size 5
monitor capture IN1 limit duration 60
monitor capture OUT2 interface GigabitEthernet 2 out
monitor capture OUT2 match ipv4 host 192.0.2.53 host 198.51.100.10
monitor capture OUT2 buffer circular size 10
monitor capture OUT2 limit duration 60
monitor capture REV2 interface GigabitEthernet 2 in
monitor capture REV2 match ipv4 host 198.51.100.10 host 192.0.2.53
monitor capture REV2 buffer circular size 5
monitor capture REV2 limit duration 60
"""
    result = audit_operation("capture-setup", "iosxe", source)
    assert result["round_trip"] is True
    assert result["deployment_blocked"] is True
    assert result["review_reasons"] == [
        "capture-authorization-filter-interface-and-memory-review-required"
    ]
