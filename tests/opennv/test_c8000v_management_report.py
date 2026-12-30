"""Offline validation of the management projection reader."""

import pytest

from lab.c8000v import management_report


def capture(
    *, operator="input", setup=("accepted", "accepted", "accepted"), first=None, second=None
):
    rows = []
    for name, *_ in management_report.plan():
        state = "accepted"
        value = "alias" if name == "notice" else "input" if name == "operator" else "absent"
        if name == "operator":
            value = operator
        rows.append(f"{name}|{state}|absent|{value}|{value}|none")
    first = first or ("input", "input", "input", "0", "0")
    second = second or first
    rows += [
        "setup|" + "|".join(setup),
        "first|" + "|".join(first),
        "second|" + "|".join(second),
        "cleanup|accepted",
    ]
    return "\n".join(rows) + "\n"


def test_plan_is_pinned():
    assert len(management_report.plan()) == 21


def test_replay_reports_readback_and_does_not_equate_acceptance_with_confirmation(tmp_path):
    path = tmp_path / "management.txt"
    path.write_text(capture(operator="absent", first=("input", "absent", "input", "0", "0")))
    observed, epc = management_report.replay(path)
    assert observed["notice"]["grade"] == "alias"
    assert observed["operator"]["grade"] == "unobserved"
    assert epc["matching"]
    assert epc["commands"][0]["confirmed"]
    assert not epc["commands"][1]["confirmed"]
    assert epc["cleanup"] == "accepted"


def test_replay_rejects_tampering_and_preexisting_declarations(tmp_path):
    path = tmp_path / "management.txt"
    original = capture()
    for bad in (
        original.replace("setup|", "setup|accepted|", 1),
        original.replace("first|input", "first|unknown", 1),
        original.replace("cleanup|accepted", "cleanup|mystery"),
        original.replace("notice|accepted|absent", "notice|accepted|input"),
        original.replace("first|input|input", "first|input|alias"),
        original.replace("first|input|input|input|0|0", "first|input|input|input|0_1|0"),
        original.rstrip("\n"),
    ):
        path.write_text(bad)
        with pytest.raises(ValueError):
            management_report.replay(path)


def test_replay_marks_unstable_or_diagnostic_epc_unconfirmed(tmp_path):
    path = tmp_path / "management.txt"
    path.write_text(capture(second=("input", "absent", "input", "0", "0")))
    _, epc = management_report.replay(path)
    assert not epc["matching"]
    assert all(not command["confirmed"] for command in epc["commands"])
    path.write_text(capture(first=("input", "input", "input", "0", "1")))
    _, epc = management_report.replay(path)
    assert not any(command["confirmed"] for command in epc["commands"])
    path.write_text(capture(first=("input", "input", "input", "1", "0")))
    _, epc = management_report.replay(path)
    assert not any(command["confirmed"] for command in epc["commands"])


def test_selected_config_and_temporary_setup_are_separate(tmp_path):
    from opennv_rosetta import parse, translate
    from opennv_rosetta.capture_plan import parse_capture_plan, render_capture_plan

    path = tmp_path / "trial.txt"
    data = capture(first=("alias", "input", "input", "0", "0"))
    path.write_text(data)
    fragment = management_report.selected(path)
    assert "monitor capture" not in fragment and "secret" not in fragment
    assert fragment == "banner motd ^CROSETTA LAB ACCESS^C\nusername LAB-OP privilege 5\n"
    model = parse("iosxe", fragment)
    assert parse("iosxe", translate("iosxe", model)) == model
    setup = management_report.capture_parameters(path)
    assert "GigabitEthernet1 both" in setup
    assert all(token not in setup for token in (" start", " export", " stop"))
    plan = parse_capture_plan("iosxe", setup)
    assert parse_capture_plan("iosxe", render_capture_plan("iosxe", plan)) == plan
    path.write_text(data.replace("second|alias", "second|absent"))
    assert management_report.capture_parameters(path) is None
    path.write_text(data.replace("setup|accepted", "setup|rejected"))
    assert management_report.capture_parameters(path) is None
