"""Offline replay of captured EOS event declaration/package observations."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.event_registration import Projection, render
from opennv_rosetta.native import inspect

CAPTURE = Path(__file__).parents[2] / "fixtures/captures/eos/declarations/observations.json"


def observation():
    return json.loads(CAPTURE.read_text(encoding="utf-8"))


def native(lines):
    return "\n".join(lines) + ("\n" if lines else "")


def project_event(text):
    projection = Projection("eos")
    residual = [
        stmt.command for stmt in inspect("eos", text).statements if not projection.consume(stmt)
    ]
    return projection.data(), residual


def test_capture_plan_digest_phases_outcomes_and_sanitized_readbacks():
    report = observation()
    assert (
        report["plan_sha256"] == "f64e539695a534d5ccbf7a7f1e6f3a1e1a02e20fa2b5592e91e6778dd85340d9"
    )
    assert report["preflight"] is True
    assert report["complete"] is True
    assert list(report["phases"]) == ["initial", "changed", "restored", "removed"]
    assert [phase["outcomes"] for phase in report["phases"].values()] == [
        [["prompt", 2], ["prompt", 2], ["prompt", 2], ["diagnostic", 0]],
        [["prompt", 2], ["diagnostic", 1], ["diagnostic", 1]],
        [["prompt", 2]],
        [["prompt", 1]],
    ]
    assert [
        [kind for kind, _count in report["phases"][name]["outcomes"]].count("diagnostic")
        for name in report["phases"]
    ] == [1, 2, 0, 0]
    assert [
        sum(count for kind, count in report["phases"][name]["outcomes"] if kind == "diagnostic")
        for name in report["phases"]
    ] == [0, 2, 0, 0]
    for phase in report["phases"].values():
        assert phase["immediate"] == phase["repeat"]
        assert phase["immediate"]["unknown"] == 0
    assert report["phases"]["removed"]["immediate"] == {"lines": [], "unknown": 0}


@pytest.mark.parametrize("phase_name", ["initial", "changed", "restored"])
def test_captured_event_readbacks_round_trip_through_main_projection(phase_name):
    phase = observation()["phases"][phase_name]
    for when in ("immediate", "repeat"):
        original = native(phase[when]["lines"])
        model = parse("eos", original)
        assert model[ROOT]["event-registration"]["event-handler"] == [
            {
                "name": "LAB-LINK",
                "action": "echo",
                "message": "LAB_LINK",
                "trigger": "interface-operstatus",
                "interface": 1,
                "delay": {"initial": 60, "changed": 15, "restored": 60}[phase_name],
            }
        ]
        assert parse("eos", translate("eos", model)) == model


def test_removed_capture_is_empty_through_main_projection():
    phase = observation()["phases"]["removed"]
    for when in ("immediate", "repeat"):
        model = parse("eos", native(phase[when]["lines"]))
        assert model == {ROOT: {}}
        assert parse("eos", translate("eos", model)) == model


def test_captured_compact_and_documented_spaced_interface_spellings_project_same():
    compact = (
        "event-handler LAB-LINK\n"
        " action bash echo LAB_LINK\n"
        " trigger on-intf Ethernet1 operstatus\n"
        " delay 60\n"
    )
    spaced = compact.replace("Ethernet1", "ethernet 1")
    compact_data, compact_residual = project_event(compact)
    spaced_data, spaced_residual = project_event(spaced)
    assert compact_residual == spaced_residual == []
    assert compact_data == spaced_data
    assert render("eos", compact_data) == spaced


@pytest.mark.parametrize(
    "trigger",
    [
        "trigger on-intf Ethernet0 operstatus",
        "trigger on-intf Ethernet10000 operstatus",
        "trigger on-intf ethernet1 operstatus",
        "trigger on-intf Ethernet 1 operstatus",
        "trigger on-intf Ethernet1 ip",
    ],
)
def test_compact_trigger_rejects_unsupported_or_out_of_range_forms(trigger):
    text = f"event-handler SAFE\n action bash echo TOKEN\n {trigger}\n"
    with pytest.raises(ConfigError):
        project_event(text)


def test_real_repository_diagnostics_cover_the_primary_example():
    from lab.eos.declarations import probe
    from opennv_rosetta import check_device

    assert observation()["plan_sha256"] == probe.signature(probe.PHASES)
    report = json.loads(CAPTURE.with_name("repositories.json").read_text())
    assert report["preflight"] is True and report["complete"] is True
    assert report["plan_sha256"] == probe.signature(probe.REPOSITORIES)
    assert (
        report["plan_sha256"] == "ea3bf036ae73dfc932c7e40d828228dddd4c271416188b8f83f688d325fb8a27"
    )
    assert list(report["phases"]) == list(probe.REPOSITORIES)
    for name, steps in probe.REPOSITORIES.items():
        phase = report["phases"][name]
        assert phase["outcomes"] == [["diagnostic", len(steps[0]) - 1, "Invalid input"]]
        assert phase["immediate"] == phase["repeat"] == {"lines": [], "unknown": 0}
    rows = json.loads((CAPTURE.parents[3] / "research/eos.json").read_text())
    example = next(row["native"] for row in rows if row["id"] == "eos-extension-repository-url")
    assert example == native(probe.REPOSITORIES["global"][0])
    result = check_device("eos", example).candidate
    assert result.round_trip and not result.passed
    assert "eos-extension-repository-ceos-4-35-8m-syntax-review-required" in result.issues


def test_package_diagnostics_and_declaration_filter_never_publish_unknown_content():
    from lab.eos.declarations import probe

    assert probe.diagnostic("% Invalid input (sensitive)") == "Invalid input"
    assert probe.diagnostic("% sensitive") == "other"
    raw = "management package\n   repository sensitive\n!\n"
    assert probe.project(raw) == {"lines": ["management package"], "unknown": 1}
