"""Check membership, limits, and profile-specific Ethernet aggregation without a guest."""

import copy
import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

CASES = Path(__file__).resolve().parents[2] / "fixtures/research"


def controls(*children, interface="Port-Channel12"):
    return "interface " + interface + "\n" + "".join("   " + line + "\n" for line in children)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "eos"])
def test_research_groups_preserve_every_field_and_incomplete_members(profile):
    cases = [
        c
        for c in json.loads((CASES / (profile + ".json")).read_text())
        if c["id"].startswith(profile + "-lacp-")
        and c["feature"] == "lacp-port-channel"
        and ("lacp " in c["native"] or "min-links" in c["native"])
    ]
    assert len(cases) >= 8
    for c in cases:
        native = c["native"]
        data = parse(profile, native)
        frozen = copy.deepcopy(data)
        rendered = translate(profile, data)
        assert parse(profile, rendered) == data == frozen, c["id"]
        report = check_device(profile, native, readback=rendered)
        assert report.comparison in {"identical", "equivalent-model"}
        assert report.candidate.unresolved == report.readback.unresolved
        if c["id"].endswith("-minimum-fragment"):
            assert {item.code for item in report.candidate.unresolved} == {"lacp-minimum-members"}
        if c["id"].endswith("-aggregate-elsewhere"):
            assert {item.code for item in report.candidate.unresolved} == {"lacp-port-channel"}
        if c["id"].endswith("-standalone-priority"):
            assert {item.code for item in report.candidate.unresolved} == {
                "lacp-member-channel-group"
            }


@pytest.mark.parametrize(
    "profile,selection,timer",
    [
        ("ios", "range Gi 1/0/2 - 4", "rate"),
        ("iosxe", "range Te 1/0/2 - 4", "rate"),
        ("eos", "Ethernet2-4", "timer"),
    ],
)
def test_range_and_explicit_members_compare_equal(profile, selection, timer):
    channel = "Port-Channel12" if profile == "eos" else "Port-channel12"
    config = (
        f"interface {channel}\n port-channel min-links 2\ninterface {selection}\n"
        f" channel-group 12 mode passive\n lacp port-priority 300\n lacp {timer} fast\n"
    )
    data = parse(profile, config)
    members = [p for p in data[ROOT]["interfaces"]["interface"] if p["name"] != channel]
    assert len(members) == 3 and len({p["name"] for p in members}) == 3
    assert all(
        p["config"]["lacp"] == {"profile": profile, "rate": "fast", "port-priority": 300}
        for p in members
    )
    out = translate(profile, data)
    assert out.count("lacp port-priority 300") == 3
    assert check_device(profile, config, readback=out).comparison == "equivalent-model"
    changed = out.replace("lacp port-priority 300", "lacp port-priority 200", 1)
    assert check_device(profile, config, readback=changed).comparison == "different"


@pytest.mark.parametrize("value", [0, 1, 599, 600])
def test_review_timer_zero_is_present(value):
    original = f"lacp system-priority 0\nport-channel min-links review interval {value}\n"
    data = parse("eos", original)
    row = data[ROOT]["system"]["config"]["lacp"]
    assert row == {"profile": "eos", "system-priority": 0, "min-links-review-interval": value}
    assert parse("eos", translate("eos", data)) == data
    report = check_device("eos", original, readback="lacp system-priority 0\n")
    assert report.comparison == "different"
    assert "lacp-global-review-timer-affects-all-bundles" in report.candidate.issues


@pytest.mark.parametrize("mode", ["static", "individual"])
@pytest.mark.parametrize("timeout", [1, 29, 30, 90, 300])
def test_fallback_is_distinct_from_static_channel_membership(mode, timeout):
    native = controls(
        f"port-channel lacp fallback {mode}", f"port-channel lacp fallback timeout {timeout}"
    )
    native += controls(
        "channel-group 12 mode active",
        "lacp timer normal",
        "lacp port-priority 0",
        interface="Ethernet2",
    )
    model = parse("eos", native)
    settings = model[ROOT]["interfaces"]["interface"][0]["config"]["lacp"]
    assert settings["fallback-mode"] == mode and settings["fallback-timeout"] == timeout
    assert parse("eos", translate("eos", model)) == model
    without_mode = native.replace(f"   port-channel lacp fallback {mode}\n", "")
    report = check_device("eos", native, readback=without_mode)
    assert report.comparison == "different"
    assert "lacp-unbundled-forwarding-review-required" in report.candidate.issues
    assert "lacp-fallback-timeout-without-mode" in report.readback.issues
    assert ("lacp-short-fallback-timeout-review-required" in report.candidate.issues) == (
        timeout < 30
    )
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "command",
    [
        "lacp timer fast",
        "lacp port-priority 2",
        "port-channel lacp fallback",
        "port-channel lacp fallback dynamic",
        "port-channel lacp fallback timeout 0",
        "port-channel lacp fallback timeout 301",
        "port-channel min-links 65536",
        "port-channel min-links 002",
        "lacp suspend-individual",
        "port-channel min-links " + ("7" * 5000),
    ],
)
def test_eos_bundle_rejects_wrong_scope_and_invalid_values(command):
    with pytest.raises(ConfigError):
        parse("eos", controls(command))


@pytest.mark.parametrize(
    "command",
    [
        "lacp timer slow",
        "lacp rate fast",
        "lacp port-priority -1",
        "lacp port-priority 65536",
        "port-channel min-links 2",
        "port-channel lacp fallback individual",
        "lacp max-bundle 3",
    ],
)
def test_eos_member_rejects_wrong_scope_and_invalid_values(command):
    with pytest.raises(ConfigError):
        parse("eos", controls(command, interface="Ethernet1"))


def test_profile_and_explicit_activation_boundaries():
    native = "lacp system-priority 13\n" + controls(
        "lacp port-priority 5", "lacp timer fast", interface="Ethernet1"
    )
    data = parse("eos", native)
    cfg = data[ROOT]["interfaces"]["interface"][0]["config"]
    cfg["lacp"]["profile"] = "nxos"
    with pytest.raises(ConfigError):
        validate(data)
    for extra in ("lacp timer normal", "lacp port-priority 7", "channel-group 2 mode on"):
        with pytest.raises(ConfigError):
            parse("eos", native + "   " + extra + "\n")
    for line in (
        "lacp system-priority 65536",
        "port-channel min-links review interval 601",
        "port-channel min-links review interval -1",
        "lacp system-priority 13",
    ):
        with pytest.raises(ConfigError):
            parse("eos", native + line + "\n")


@pytest.mark.parametrize(
    "name,profile,settings",
    [
        ("Port-channel1", "iosxe", {"max-bundle": 9}),
        ("Port-channel1", "iosxe", {"max-bundle": 3, "min-links": 3}),
        ("Port-channel129", "iosxe", {"min-links": 5}),
        ("Port-channel128", "iosxe", {"min-links": 1}),
        ("Port-channel7", "ios", {"min-links": 9}),
        ("port-channel2", "nxos", {"min-links": 33}),
        ("port-channel2", "nxos", {"min-links": 4, "max-bundle": 3}),
        ("port-channel2", "nxos", {"port-priority": 5}),
        ("Ethernet1/4", "nxos", {"rate": "normal"}),
        ("Ethernet1/4", "eos", {"min-links": 1}),
        ("Ethernet1/4", "eos", {"fallback-timeout": 30}),
        ("Port-Channel2", "eos", {"rate": "fast"}),
        ("Loopback1", "iosxe", {"rate": "fast"}),
        ("Ethernet1.10", "eos", {"rate": "fast"}),
        ("Port-Channel65536", "eos", {"min-links": 1}),
    ],
)
def test_scope_in_yang_even_before_python_validation(name, profile, settings):
    from yangson.enumerations import ContentType
    from yangson.exceptions import YangsonException

    from opennv_rosetta.model import datamodel

    cfg = {"name": name, "lacp": {"profile": profile, **settings}}
    data = {ROOT: {"interfaces": {"interface": [{"name": name, "config": cfg}]}}}
    with pytest.raises(YangsonException):
        datamodel().from_raw(data).validate(ctype=ContentType.config)


def test_zero_minimum_does_not_satisfy_the_separate_membership_requirement():
    text = controls("port-channel min-links 0")
    assert "port-channel min-links 0" in translate("eos", parse("eos", text))
    missing = check_device("eos", text).candidate.unresolved
    assert {issue.code for issue in missing} == {"lacp-aggregate-members"}
