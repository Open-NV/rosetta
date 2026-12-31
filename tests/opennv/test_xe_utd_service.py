"""Service selection, redirect ownership and failure settings on autonomous XE."""

from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import (
    PLATFORMS,
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    translate,
    validate,
)
from opennv_rosetta.openconfig import to_openconfig

KEY = "xe-utd-service"
SELECT = "xe-utd-enabled"
STANDARD = "utd\n engine standard\n"
GLOBAL = "utd\n all-interfaces\n engine standard\n"
PORT = "interface GigabitEthernet0/0/1\n utd enable\n"
ADVANCED = "utd engine advanced\n threat detection\nutd\n engine advanced\n"
EXAMPLE = (Path(__file__).parents[2] / "examples/iosxe-utd.cfg").read_text()


@pytest.mark.parametrize("text", [EXAMPLE, STANDARD, PORT])
def test_openconfig_export_cannot_discard_the_inspection_scope(text):
    with pytest.raises(ConfigError):
        to_openconfig(parse("iosxe", text), platform="iosxe")


def test_policy_selection_and_redirect_remain_distinct():
    initial = parse("iosxe", EXAMPLE)
    device = initial[ROOT]
    assert device[KEY] == {
        "profile": "iosxe",
        "redirect": {"type": "VirtualPortGroup", "number": 1, "syntax": "spaced"},
        "engine": {"mode": "standard", "fail-close": True},
    }
    assert device["utd-threat-inspection"]["threat-inspection"] == {
        "mode": "detection",
        "policy": "security",
    }
    a, b = device["interfaces"]["interface"]
    assert a["config"][SELECT] and SELECT not in b["config"]
    rendered = translate("iosxe", initial)
    assert rendered == EXAMPLE
    assert rendered.count(" utd enable\n") == 1
    assert "all-interfaces" not in rendered
    assert parse("iosxe", rendered) == initial
    assert merge(initial, initial) == initial
    report = check_device("iosxe", EXAMPLE, readback=rendered)
    assert report.comparison in {"equivalent-model", "identical"}
    assert "utd-engine-failure-may-drop-traffic" in report.candidate.issues
    assert "utd-c8000v-17-18-5-lab-rejection-review-required" in report.candidate.issues
    assert not report.passed_offline_checks


def test_missing_failure_action_is_not_explicit_and_flags_possible_bypass():
    original = parse("iosxe", GLOBAL)
    assert original[ROOT][KEY]["engine"] == {"mode": "standard"}
    output = translate("iosxe", original)
    assert "fail" not in output and "redirect" not in output and "utd enable" not in output
    assert "all-interfaces" in output
    check = check_device("iosxe", GLOBAL, readback=GLOBAL + "  fail close\n")
    assert check.comparison == "different"
    assert {
        "utd-engine-failure-may-bypass-inspection",
        "utd-all-routed-interfaces-review-required",
    } <= set(check.candidate.issues)
    assert "utd-engine-failure-may-drop-traffic" not in check.candidate.issues


def test_scope_and_port_state_changes_are_visible():
    report = check_device("iosxe", STANDARD + PORT, readback=GLOBAL)
    assert report.comparison == "different"
    changed = check_device("iosxe", PORT + " shutdown\n")
    assert {"utd-selected-interface-shutdown", "utd-service-engine-not-shown"} <= set(
        changed.candidate.issues
    )
    with pytest.raises(ConfigError):
        merge(parse("iosxe", PORT), parse("iosxe", GLOBAL))


@pytest.mark.parametrize(
    "name", ["GigabitEthernet0/0/1.410", "TenGigabitEthernet1/0/2", "Vlan410", "HundredGigE0/1/2"]
)
def test_ethernet_scopes_and_spaced_header(name):
    native = f"interface {name}\n utd enable\n"
    model = parse("iosxe", native)
    assert parse("iosxe", translate("iosxe", model)) == model
    assert parse("iosxe", PORT.replace("GigabitEthernet0", "gigabitethernet 0")) == parse(
        "iosxe", PORT
    )


@pytest.mark.parametrize("number", [0, 1, 31])
@pytest.mark.parametrize("spelling", ["VirtualPortGroup ", "virtualPortGroup ", "VirtualPortGroup"])
def test_data_port_number_and_hierarchy(spelling, number):
    model = parse("iosxe", f"utd\n redirect interface {spelling}{number}\n engine standard")
    assert model[ROOT][KEY]["redirect"]["number"] == number
    assert f"redirect interface VirtualPortGroup {number}\n" in translate("iosxe", model)


@pytest.mark.parametrize("rate", [1000, 2000000, 4000000])
@pytest.mark.parametrize("spelling", ["redirect interface", "redirect-interface"])
def test_advanced_rate_and_redirect_spelling(spelling, rate):
    native = ADVANCED + f"  fail close\n  rate {rate}\n {spelling} BDI 10\n" + PORT
    model = parse("iosxe", native)
    service = model[ROOT][KEY]
    assert service["advanced-detection"]
    assert service["engine"] == {"mode": "advanced", "rate-pps": rate, "fail-close": True}
    assert f"{spelling} BDI 10" in translate("iosxe", model)
    assert (
        "utd-advanced-sensor-release-and-rate-review-required"
        in check_device("iosxe", native).candidate.issues
    )


@pytest.mark.parametrize(
    "native",
    [
        "utd",
        "utd engine advanced",
        "utd engine advanced\n threat protection",
        "utd enable",
        "utd\n fail close",
        "utd\n engine other",
        "utd\n redirect interface VirtualPortGroup 32",
        "utd\n redirect interface VirtualPortGroup 01",
        "utd\n redirect interface VirtualPortGroup -1",
        "utd\n redirect-interface VirtualPortGroup 1",
        "utd\n redirect interface BDI 0",
        "utd\n redirect interface GigabitEthernet0/0/1",
        "utd\n redirect interface BDI 1\n redirect interface BDI 2",
        "utd\n all-interfaces\n all-interfaces",
        "utd\n all-interfaces\n  fail close",
        STANDARD + "  rate 2000",
        STANDARD + "  fail open",
        STANDARD + "  fail close\n  fail close",
        STANDARD + " redirect interface BDI 10",
        STANDARD + " engine advanced",
        STANDARD + STANDARD,
        ADVANCED + "  rate 999",
        ADVANCED + "  rate 4000001",
        ADVANCED + "  rate 1000\n  rate 1000",
        ADVANCED + " redirect interface VirtualPortGroup 1",
        ADVANCED + "  rate 1000\n   fail close",
        PORT + " utd enable",
        PORT + " switchport",
        PORT + " switchport mode access",
        PORT.replace("GigabitEthernet0/0/1", "Vlan4095"),
        PORT.replace("GigabitEthernet0/0/1", "Unknown1"),
        GLOBAL + PORT,
        EXAMPLE.replace(" engine standard\n  fail close", " engine advanced\n  fail close"),
        "utd engine standard\n threat-inspection\n  threat protection\n  policy security\n"
        + ADVANCED,
    ],
)
def test_ambiguous_conflicting_and_unknown_commands_fail(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


@pytest.mark.parametrize("profile", sorted(set(PLATFORMS) - {"iosxe"}))
@pytest.mark.parametrize("native", [PORT, GLOBAL])
def test_attachments_cannot_follow_a_translation_to_another_platform(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)
    with pytest.raises(ConfigError):
        translate(profile, parse("iosxe", native))


@pytest.mark.parametrize(
    "change",
    [
        {"profile": "iosxe_sdwan"},
        {"all-interfaces": False},
        {"advanced-detection": True},
        {"engine": {"mode": "standard", "fail-close": False}},
        {"engine": {"mode": "advanced", "rate-pps": True}},
        {"redirect": {"type": "BDI", "number": 1, "syntax": "spaced"}},
        {"redirect": {"type": "VirtualPortGroup", "number": 32, "syntax": "spaced"}},
        {"redirect": {"type": "VirtualPortGroup", "number": 0, "syntax": "hyphenated"}},
        {"unexpected": True},
    ],
)
def test_invalid_model_fails_before_render(change):
    data = parse("iosxe", GLOBAL)
    data[ROOT][KEY].update(deepcopy(change))
    with pytest.raises(ConfigError):
        validate(data)
