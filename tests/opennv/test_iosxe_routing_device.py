"""The complete routing candidate and the pinned serial plan must agree."""

import json
from pathlib import Path

import pytest

from lab.c8000v.replay_routing import plan
from lab.c8000v.routing_report import assemble
from opennv_rosetta import check_device, parse, translate

DATA = Path(__file__).resolve().parents[2] / "fixtures/devices/iosxe-routing"
CANDIDATE = (DATA / "candidate.cfg").read_text()
MODEL = json.loads((DATA / "model.json").read_text())
CHANGES = json.loads((DATA / "changes.json").read_text())


def test_routing_model_and_links():
    assert list(CHANGES) == [row[0] for row in plan()]
    assert sum(map(bool, CHANGES.values())) == 23
    assert assemble({"v6-routing": None}) == (DATA / "initial.cfg").read_text()
    assert assemble({}) == CANDIDATE
    assert parse("iosxe", CANDIDATE) == MODEL
    rendered = translate("iosxe", MODEL)
    assert parse("iosxe", rendered) == MODEL
    report = check_device("iosxe", CANDIDATE, readback=rendered)
    assert report.comparison == "equivalent-model"
    assert not report.candidate.unresolved
    assert set(report.candidate.issues) == {
        "iosxe-bgp-community-advertisement-review-required",
        "redistribution-route-export-review-required",
    }
    assert not report.passed_offline_checks


@pytest.mark.parametrize("name", list(CHANGES))
def test_drop_one_declaration_or_section(name):
    report = check_device("iosxe", CANDIDATE, readback=assemble({name: None}))
    invalid = name in {"session", "as", "peer-policy", "inbound", "client", "client6", "inherit"}
    assert report.comparison == ("unavailable" if invalid else "different")
    assert not report.passed_offline_checks
    if name in {"filter", "policy", "ospf"}:
        assert report.readback.unresolved


@pytest.mark.parametrize("name", [k for k, v in CHANGES.items() if v])
def test_change_a_value_in_one_scope(name):
    report = check_device("iosxe", CANDIDATE, readback=assemble({name: CHANGES[name]}))
    invalid = name in {
        "bgp",
        "session",
        "peer-policy",
        "client",
        "client6",
        "inherit",
        "policy-link",
    }
    assert report.comparison == ("unavailable" if invalid else "different")
    assert not report.passed_offline_checks
    if name == "export":
        assert "unfiltered-redistribution-review-required" in report.readback.issues


def test_swapping_best_n_between_families_is_visible():
    changed = assemble({name: CHANGES[name] for name in ["paths", "paths6"]})
    report = check_device("iosxe", CANDIDATE, readback=changed)
    assert report.comparison == "different" and report.readback.round_trip
    assert not report.readback.unresolved


def test_case_normalization_and_short_family_names():
    aliases = {name: alias for name, _, _, _, alias in plan() if alias and name != "policy-link"}
    assert (
        check_device("iosxe", CANDIDATE, readback=assemble(aliases)).comparison
        == "equivalent-model"
    )
