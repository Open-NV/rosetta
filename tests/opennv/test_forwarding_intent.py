"""Preserve explicit defaults, interface scope and control-plane review requirements."""

from itertools import product

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate

PROFILE = "iosxe_sdwan"
KEY = "iosxe-sdwan-lan-ip"
ENABLE = "ipv6 unicast-routing\n"
DISABLE = "no " + ENABLE


@pytest.mark.parametrize("line,state", [(ENABLE, True), (DISABLE, False)])
@pytest.mark.parametrize("dns", ["", "ip dns server\n", "no ip dns server\n", "ip domain proxy\n"])
def test_qualified_forwarding_survives_order_and_false_values(line, state, dns):
    model = parse(PROFILE, dns + line)
    assert model[ROOT][KEY]["ipv6-routing"] is state
    assert parse(PROFILE, line + dns) == model
    assert parse(PROFILE, translate(PROFILE, model)) == model
    assert merge(model, model) == model
    result = check_device(PROFILE, line + dns)
    assert result.candidate.round_trip and not result.passed_offline_checks
    assert "sdwan-lan-ip-manager-preview-and-service-review-required" in result.candidate.issues
    for target in ("ios", "iosxe", "iosxr", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, model)


@pytest.mark.parametrize("first,second", list(product((ENABLE, DISABLE), repeat=2)))
def test_unordered_or_duplicate_forwarding_changes_are_not_final_state(first, second):
    with pytest.raises(ConfigError):
        parse(PROFILE, first + second)


@pytest.mark.parametrize("bad", [1, 0, None, "false", "true", [], {}])
def test_injected_global_forwarding_state_must_be_boolean(bad):
    model = parse(PROFILE, DISABLE)
    model[ROOT][KEY]["ipv6-routing"] = bad
    with pytest.raises(ConfigError):
        translate(PROFILE, model)


def test_manager_omitted_default_cannot_cover_a_requested_removal():
    base = "no ip dns server\n"
    assert "ipv6-routing" not in parse(PROFILE, base)[ROOT][KEY]
    for observed in (base, base + ENABLE):
        result = check_device(PROFILE, base + DISABLE, readback=observed)
        assert result.comparison == "different" and not result.passed_offline_checks


@pytest.mark.parametrize(
    "profile,port,redirect",
    [
        ("ios", "GigabitEthernet0/1", "ip redirects"),
        ("iosxe", "GigabitEthernet1", "ip redirects"),
        ("nxos", "Ethernet1/1", "ip redirects"),
        ("iosxr", "GigabitEthernet0/0/0/0", "ipv4 redirects"),
        (PROFILE, "GigabitEthernet1", "ip redirects"),
    ],
)
def test_redirect_settings_survive_only_on_the_original_profile(profile, port, redirect):
    header = f"interface {port}\n "
    left = header + "no " + redirect + "\n"
    right = header + redirect + "\n"
    candidate = parse(profile, left)
    assert merge(candidate, candidate) == candidate
    with pytest.raises(ConfigError):
        merge(candidate, parse(profile, right))
    for target in {"ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "sonic", "vyos"} - {
        profile
    }:
        with pytest.raises(ConfigError):
            translate(target, candidate)
    comparison = check_device(profile, left, readback=right)
    assert comparison.comparison == "different"
    assert "icmp-control-plane-review-required" in comparison.candidate.issues
    if profile == PROFILE:
        assert any("manager-preview" in issue for issue in comparison.candidate.issues)
    assert not comparison.passed_offline_checks
    for invalid in [
        header + redirect + "\n " + redirect,
        header + redirect + " extra",
        redirect + "\n",
    ]:
        with pytest.raises(ConfigError):
            parse(profile, invalid)


def test_global_timers_and_interface_generation_are_independent():
    command = "ip icmp rate-limit unreachable 250\ninterface GigabitEthernet1\n no ip unreachables\n ip redirects\n"
    model = parse("iosxe", command)
    device = model[ROOT]
    assert device["system"]["config"]["icmp"]["unreachable-rate-ms"] == 250
    port = device["interfaces"]["interface"][0]["config"]["ipv4-icmp"]
    assert port == {"profile": "iosxe", "unreachables-enabled": False, "redirects-enabled": True}
    assert parse("iosxe", translate("iosxe", model)) == model
