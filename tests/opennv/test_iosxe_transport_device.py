"""Verify each setting in the fixed standalone IOS XE routing experiment."""

import json
from pathlib import Path

import pytest

from lab.c8000v.replay_routing import plan
from lab.c8000v.routing_report import assemble
from opennv_rosetta import check_device, parse, translate

DATA = Path(__file__).resolve().parents[2] / "fixtures/devices/iosxe-transport"
CANDIDATE = (DATA / "candidate.cfg").read_text()
MODEL = json.loads((DATA / "model.json").read_text())
CHANGES = json.loads((DATA / "changes.json").read_text())
STEPS = plan(transport=True)


def compare(**edits):
    return check_device("iosxe", CANDIDATE, readback=assemble(edits, transport=True))


def test_transport_intent_and_rendering():
    assert assemble({}, transport=True) == CANDIDATE
    assert parse("iosxe", CANDIDATE) == MODEL
    rendered = translate("iosxe", MODEL)
    assert parse("iosxe", rendered) == MODEL
    report = check_device("iosxe", CANDIDATE, readback=rendered)
    assert report.comparison == "equivalent-model"
    assert not report.candidate.unresolved
    assert set(report.candidate.issues) == {
        "bgp-link-state-export-and-collector-review-required",
        "iosxe-bgp-community-advertisement-review-required",
        "iosxe-bmp-collector-session-and-export-review-required",
        "iosxe-vpn-provider-peering-and-label-review-required",
        "mpls-label-forwarding-review-required",
        "vpn-route-leak-and-reachability-review-required",
    }
    assert not report.passed_offline_checks


@pytest.mark.parametrize("name", [step[0] for step in STEPS])
def test_drop_one_setting_or_section(name):
    report = compare(**{name: None})
    invalid = name in {"peer", "bmp", "bmp-host", "net"}
    assert report.comparison == ("unavailable" if invalid else "different")
    assert not report.passed_offline_checks


@pytest.mark.parametrize("name", list(CHANGES))
def test_edit_single_setting(name):
    assert name in {step[0] for step in STEPS}
    report = compare(**{name: CHANGES[name]})
    invalid = name in {"monitor", "isis-type"}
    assert report.comparison == ("unavailable" if invalid else "different")
    assert not report.passed_offline_checks


def test_vpn_family_spelling_does_not_hide_changes():
    short = {
        name: alias
        for name, _, _, _, alias in STEPS
        if name in {"vpn4", "vpn6", "vrf-v4", "vrf-v6"}
    }
    assert compare(**short).comparison == "equivalent-model"
    for names in [
        ("v4-import", "v4-export"),
        ("v6-import", "v6-export"),
        ("vpn4-rt", "vpn6-rt"),
        ("ldp-id",),
        ("isis-export",),
        ("bmp-host",),
    ]:
        changed = {name: CHANGES[name] for name in names}
        assert compare(**short, **changed).comparison == "different"


def test_identical_neighbor_commands_on_two_families_are_independent():
    move = {"vpn4-peer": None, "vpn6-peer": None}
    assert compare(**move).comparison == "different"
    missing = compare(**{"vpn6-peer": None})
    assert "iosxe-vpn-provider-active-peer-unconfirmed" in missing.readback.issues
