"""Test the planned comparison offline and distinguish both incomplete guest attempts."""

import json
import re
from pathlib import Path

import pytest

from lab.vyos.brace import capture
from opennv_rosetta import check_device, parse
from opennv_rosetta.native import inspect
from opennv_rosetta.render import normalized
from opennv_rosetta.vyos_tree import render

LAB = Path(__file__).resolve().parents[2] / "lab/vyos/brace"
CASES = LAB.parents[2] / "fixtures/captures/vyos/brace"


def test_both_expected_forms_and_planned_commands_agree():
    tree = (LAB / "expected.cfg").read_text()
    commands = (LAB / "expected.set").read_text()
    source = (LAB / "run.exp").read_text()
    sent = re.findall(r"^\s*\{(set [^{}]*)\}$", source, re.MULTILINE)
    assert len(sent) == len(capture.EXPECTED) == 7
    assert capture.ISO_SHA in source
    original = "\n".join(sent) + "\n"

    def paths(text):
        return sorted(s.fields for s in inspect("vyos", text).statements)

    assert paths(original) == paths(commands) == paths(tree)
    assert check_device("vyos", tree, readback=commands).passed_offline_checks
    model = parse("vyos", commands)
    assert normalized(model) == normalized(parse("vyos", render(model)))
    assert normalized(model) == normalized(parse("vyos", tree))


def test_select_only_known_paths_and_exact_commands():
    tree = (LAB / "expected.cfg").read_text()
    commands = (LAB / "expected.set").read_text()
    additional = "service {" + "\n        unrelated PRIVATE"
    assert capture.selected_tree(tree.replace("service {", additional)) == tree
    assert capture.selected_commands("set PRIVATE\n" + commands) == commands
    with pytest.raises(ValueError):
        capture.selected_tree(tree.replace("vif 410", "vif 411"))
    with pytest.raises(ValueError):
        capture.selected_tree(tree + tree)
    with pytest.raises(ValueError):
        capture.selected_commands(commands.replace("198.51.100.2", "198.51.100.3"))
    with pytest.raises(ValueError):
        capture.selected_commands(commands + commands)


def test_neither_incomplete_attempt_counts_as_device_readback():
    for trial in (1, 2):
        report = json.loads((CASES / f"trial-{trial}.json").read_text())
        assert report["exit_code"] == 124 and report["guest_removed"]
        assert report["outcome"] == "incomplete"
        assert not report["commit_observed"] and not report["readback_retained"]
        assert report["network"] == "none" and report["cpus"] == 1
        assert report["pinned_sha256"] == capture.ISO_SHA
        assert report["recorded_stages"] == ([] if trial == 1 else ["verified", "boot"])
        assert len(report["planned_commands"]) == 7
        if trial == 2:
            assert report["planned_commands"] == re.findall(
                r"^\s*\{(set [^{}]*)\}$", (LAB / "run.exp").read_text(), re.MULTILINE
            )
