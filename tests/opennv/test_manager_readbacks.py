"""Saved device views are compared independently against the Manager proposal."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta import audit_preview, audit_readbacks
from opennv_rosetta.cli import main

EXAMPLES = Path(__file__).parents[2] / "fixtures" / "manager"
VIEWS = EXAMPLES / "readbacks"
RIP = (EXAMPLES / "rip-passive.json").read_text()
SDWAN = (VIEWS / "rip-sdwan.cfg").read_text()
RUNNING = (VIEWS / "rip-running.cfg").read_text()
OMITTED = (VIEWS / "rip-omitted.cfg").read_text()
BEFORE = json.loads(RIP)["existingConfig"]
URPF = (EXAMPLES / "urpf-cli-addon.json").read_text()
FILTER = json.loads(URPF)["newConfig"]
NO_FILTER = (VIEWS / "urpf-omitted.cfg").read_text()


def assert_private(report):
    for value in ("lab-edge", "10.255.", "LAB-", "192.0.", "GigabitEthernet", "198.51.", "PRIVATE"):
        assert value not in report


def test_matching_rip_views_allow_layout_changes_and_keep_preview_report():
    assert SDWAN != RUNNING
    result = audit_readbacks(RIP, SDWAN, RUNNING.replace("\n", "\r\n"))
    assert result.accepted and not result.findings
    assert result.preview == audit_preview(RIP)
    assert result.views_agree is True
    assert result.sdwan_running == result.running == "matches-proposal"
    assert_private(json.dumps(asdict(result)))


@pytest.mark.parametrize(
    "left,right,sdwan,running,agree",
    [
        (SDWAN, OMITTED, "matches-proposal", "different", False),
        (OMITTED, RUNNING, "different", "matches-proposal", False),
        (OMITTED, OMITTED, "different", "different", True),
        (BEFORE, BEFORE, "matches-baseline", "matches-baseline", True),
        (BEFORE, RUNNING, "matches-baseline", "matches-proposal", False),
        (SDWAN, "!", "matches-proposal", "empty", None),
        ("\x00PRIVATE", RUNNING, "invalid", "matches-proposal", None),
        (SDWAN, RUNNING + "unknown PRIVATE\n", "matches-proposal", "unsupported", None),
        (
            SDWAN + "interface Loopback9\n description extra\n",
            RUNNING,
            "different",
            "matches-proposal",
            False,
        ),
    ],
)
def test_missed_change_unrelated_change_or_unreadable_view_blocks_match(
    left, right, sdwan, running, agree
):
    result = audit_readbacks(RIP, left, right)
    assert not result.accepted
    assert (result.sdwan_running, result.running) == (sdwan, running)
    assert result.views_agree is agree
    assert ("device-views-disagree" in result.findings) == (agree is False)
    assert_private(json.dumps(asdict(result)))


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.json")), ids=lambda p: p.stem)
def test_two_copies_of_proposed_text_cannot_bypass_any_preview_failure(path):
    preview = path.read_text()
    candidate = json.loads(preview)["newConfig"]
    result = audit_readbacks(preview, candidate, candidate)
    assert result.accepted == audit_preview(preview).accepted
    assert set(result.preview.findings) <= set(result.findings)
    if result.accepted:
        assert result.views_agree and result.running == "matches-proposal"
    assert_private(json.dumps(asdict(result)))


@pytest.mark.parametrize(
    "text,missing",
    [
        (FILTER, False),
        (NO_FILTER, True),
        (FILTER.replace("0/0/1", "0/0/2"), True),
        (FILTER.replace("any allow-default", "rx"), True),
        (FILTER.replace(" allow-default", ""), True),
        (FILTER.replace(" ip verify", " description ip verify"), True),
        ("\x00PRIVATE", False),
    ],
)
def test_managed_urpf_presence_checks_interface_and_command_but_never_grants_support(text, missing):
    result = audit_readbacks(URPF, FILTER, text)
    assert not result.accepted and result.views_agree is None
    assert "proposed-unsupported" in result.findings
    assert "sdwan-running-urpf-line-not-found" not in result.findings
    assert ("running-urpf-line-not-found" in result.findings) is missing
    assert_private(json.dumps(asdict(result)))


def test_both_views_can_omit_the_filter():
    result = audit_readbacks(URPF, NO_FILTER, NO_FILTER)
    assert result.views_agree is True and not result.accepted
    assert result.sdwan_running == result.running == "unavailable"
    assert "sdwan-running-urpf-line-not-found" in result.findings
    assert "running-urpf-line-not-found" in result.findings


@pytest.mark.parametrize(
    "view_names,code",
    [
        (("rip-sdwan.cfg", "rip-running.cfg"), 0),
        (("rip-sdwan.cfg", "rip-omitted.cfg"), 1),
        (("rip-sdwan.cfg", "PRIVATE_FILE"), 2),
        (("rip-sdwan.cfg", "rip-sdwan.cfg"), 2),
        (("rip-sdwan.cfg",), 2),
    ],
)
def test_cli_requires_both_saved_views_and_redacts_paths(view_names, code, monkeypatch, capsys):
    args = ["rosetta", "audit-preview", str(EXAMPLES / "rip-passive.json"), "--readbacks"]
    monkeypatch.setattr(sys, "argv", args + [str(VIEWS / name) for name in view_names])
    if code:
        with pytest.raises(SystemExit) as status:
            main()
        assert status.value.code == code
    else:
        main()
    out, err = capsys.readouterr()
    assert_private(out + err)
    assert str(EXAMPLES) not in out + err
    if code == 2:
        assert not out and err
    else:
        assert not err
        assert json.loads(out)["accepted"] == (code == 0)
