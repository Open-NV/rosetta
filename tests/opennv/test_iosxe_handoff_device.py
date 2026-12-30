"""Check the whole branch router and probe every modeled setting separately."""

import json
from itertools import groupby
from pathlib import Path

import pytest

from lab.c8000v.replay_handoff import rows
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

DATA = Path(__file__).resolve().parents[2] / "fixtures/devices/iosxe-handoff"
CANDIDATE = (DATA / "candidate.cfg").read_text()
MODEL = json.loads((DATA / "model.json").read_text())
CHANGES = list(json.loads((DATA / "changes.json").read_bytes()).items())
INCOMPLETE = {
    "std4",
    "ext4",
    "ext6",
    "pbr-acl",
    "pbr-match",
    "pbr-next",
    "isis-net",
    "hub-source",
    "hub-mode",
    "hub-network",
}


def compile_plan(*, replacements=None, expected=False):
    """Keep duplicate child text under separate command parents."""
    replacements = replacements or {}
    lines = []
    for parent, group in groupby(rows(), key=lambda row: row[1]):
        if parent:
            lines.append(parent)
        for key, _, command, cli in group:
            selected = replacements.get(key, (cli or command) if expected else command)
            if selected:
                lines.append((" " if parent else "") + selected)
        if parent:
            lines.append("!")
    return "\n".join(lines) + "\n"


def test_fixed_plan_matches_the_synthetic_device_and_expected_model():
    assert [key for key, _ in CHANGES] == [row[0] for row in rows()]
    assert len(CHANGES) == len(dict(CHANGES)) == 54
    assert sum(bool(c) for _, c in CHANGES) == 45
    assert CANDIDATE == compile_plan()
    assert parse("iosxe", CANDIDATE) == MODEL
    assert parse("iosxe", translate("iosxe", MODEL)) == MODEL
    report = check_device("iosxe", CANDIDATE, readback=compile_plan(expected=True))
    assert report.comparison == "equivalent-model"
    assert report.candidate.round_trip and report.readback.round_trip
    assert not report.candidate.unresolved
    assert not report.passed_offline_checks
    assert set(report.candidate.issues) == {
        "bgp-link-state-export-and-collector-review-required",
        "configuration-history-storage-and-access-review-required",
        "dhcp-client-address-and-default-route-review-required",
        "icmp-control-plane-review-required",
        "iosxe-spf-throttle-convergence-review-required",
        "nhrp-registration-reachability-and-security-review-required",
        "pbr-forwarding-review-required",
        "redistribution-route-export-review-required",
        "unfiltered-redistribution-review-required",
    }


@pytest.mark.parametrize("key,alternate", [(k, c) for k, c in CHANGES if c])
def test_each_changed_value_is_distinct(key, alternate):
    changed = compile_plan(replacements={key: alternate})
    report = check_device("iosxe", CANDIDATE, readback=changed)
    assert report.comparison == "different"
    assert report.readback.round_trip
    assert not report.passed_offline_checks


@pytest.mark.parametrize("key", [k for k, _ in CHANGES])
def test_missing_child_is_detected_in_its_own_section(key):
    missing = compile_plan(replacements={key: ""})
    report = check_device("iosxe", CANDIDATE, readback=missing)
    assert report.comparison == ("unavailable" if key in INCOMPLETE else "different")
    assert report.readback.round_trip == (key not in INCOMPLETE)
    assert not report.passed_offline_checks


@pytest.mark.parametrize("profile", ["ios", "iosxe", "eos"])
def test_global_lldp_disablement_survives_translation(profile):
    disabled = "no lldp run\n"
    model = parse(profile, disabled)
    assert model[ROOT]["system"]["config"]["lldp-enabled"] is False
    assert translate(profile, model) == disabled
    assert check_device(profile, disabled, readback="lldp run\n").comparison == "different"
    assert check_device(profile, disabled, readback="hostname SITE2\n").comparison == "different"
    for second in ("lldp run\n", disabled):
        with pytest.raises(ConfigError):
            parse(profile, disabled + second)


@pytest.mark.parametrize("profile", ["iosxr", "nxos", "iosxe_sdwan", "vyos"])
def test_do_not_drop_an_explicit_negative_lldp_setting(profile):
    model = parse("iosxe", "no lldp run\n")
    with pytest.raises(ConfigError):
        translate(profile, model)
