"""Preserve explicit IOS timer choices independently of PAT and port notifications."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
PROFILES = ("ios", "iosxe")
CASES = {
    entry["id"]: entry["native"]
    for profile in PROFILES
    for entry in json.loads((BASE / f"fixtures/research/{profile}.json").read_text())
    if entry["id"].endswith(("-nat44-ethernet-pat-timers", "-nat44-explicit-never"))
}
TIMERS = {
    "timeout": 86400,
    "tcp-timeout": 7200,
    "udp-timeout": 180,
    "dns-timeout": 60,
    "icmp-timeout": 20,
    "syn-timeout": 30,
    "finrst-timeout": 45,
}


@pytest.mark.parametrize("profile", PROFILES)
def test_explicit_timers_preserve_interface_overload_and_independent_alerts(profile):
    raw = CASES[f"{profile}-nat44-ethernet-pat-timers"]
    model = parse(profile, raw)
    nat = model[ROOT]["nat44"]
    assert nat["translation-timeouts"] == TIMERS
    assert nat["dynamic-mapping"] == [
        {
            "position": 1,
            "access-list": "INSIDE",
            "interface": "GigabitEthernet0/1",
            "overload": True,
        }
    ]
    assert model[ROOT]["interface-logging"]["interface"] == [
        {"name": "GigabitEthernet0/0", "snmp-link-status": "disabled"},
        {"name": "GigabitEthernet0/1", "link-status": "disabled"},
    ]
    assert not check_references(model)
    rendered = translate(profile, model)
    assert [line for line in rendered.splitlines() if line.startswith("ip nat translation")] == [
        f"ip nat translation {name} {value}" for name, value in TIMERS.items()
    ]
    assert parse(profile, rendered) == model
    assert check_device(profile, raw, readback=rendered).comparison == "equivalent-model"
    for line in (
        "ip nat translation udp-timeout 180\n",
        " no snmp trap link-status\n",
        " no logging event link-status\n",
    ):
        changed = raw.replace(line, "")
        assert check_device(profile, raw, readback=changed).comparison == "different"
    with pytest.raises(ConfigError, match="NAT44"):
        merge(parse(profile, raw.replace("7200", "3600")), model)


@pytest.mark.parametrize("profile", PROFILES)
def test_numeric_zero_never_and_omitted_have_distinct_meanings_in_the_model(profile):
    raw = CASES[f"{profile}-nat44-explicit-never"]
    for form, value in (("never", "never"), ("0", 0), ("536870", 536870)):
        text = raw.replace("never", form)
        model = parse(profile, text)
        assert model[ROOT]["nat44"]["translation-timeouts"] == {
            "tcp-timeout": value,
            "udp-timeout": 120,
        }
        assert translate(profile, model) == text
        review = check_device(profile, text, readback=text)
        assert ("nat44-timeout-expiry-review-required" in review.candidate.issues) == (
            value in (0, "never")
        )
        assert check_device(profile, raw, readback=text).comparison == (
            "identical" if value == "never" else "different"
        )
    assert (
        check_device(profile, raw, readback="ip nat translation udp-timeout 120\n").comparison
        == "different"
    )


@pytest.mark.parametrize("name", TIMERS)
def test_no_implicit_defaults_or_duplicate_timer_definitions(name):
    line = f"ip nat translation {name} 41\n"
    assert translate("iosxe", parse("iosxe", line)) == line
    for second in (line, line.replace("41", "never")):
        with pytest.raises(ConfigError):
            parse("iosxe", line + second)


@pytest.mark.parametrize("value", ["-1", "01", "536871", "3.5", "NEVER", "30 extra", ""])
def test_reject_invalid_timer_values(value):
    with pytest.raises(ConfigError):
        parse("ios", f"ip nat translation tcp-timeout {value}\n")


@pytest.mark.parametrize(
    "settings",
    [
        {},
        {"timeout": False},
        {"timeout": "30"},
        {"timeout": -1},
        {"timeout": 536871},
        {"nat-udp-timeout": 60},
    ],
)
def test_reject_invalid_structured_timers(settings):
    with pytest.raises(ConfigError):
        translate(
            "iosxe", {ROOT: {"nat44": {"profile": "iosxe", "translation-timeouts": settings}}}
        )


@pytest.mark.parametrize("profile", ["iosxe_sdwan", "nxos", "iosxr", "eos", "vyos", "sonic"])
def test_timers_do_not_leak_to_other_profiles(profile):
    line = "ip nat translation timeout 600\n"
    with pytest.raises(ConfigError):
        parse(profile, line)
    with pytest.raises(ConfigError):
        translate(
            profile,
            {ROOT: {"nat44": {"profile": profile, "translation-timeouts": {"timeout": 600}}}},
        )


@pytest.mark.parametrize(
    "raw",
    [
        "interface GigabitEthernet1\n ip nat translation udp-timeout 300\n",
        "ip nat translation xyz-timeout 300\n",
        "ip nat translation port-timeout tcp 443 120\n",
        "ip nat translation max-entries 25\n",
        "no ip nat translation timeout\n",
    ],
)
def test_reject_unmodeled_or_misplaced_commands(raw):
    with pytest.raises(ConfigError):
        parse("iosxe", raw)
