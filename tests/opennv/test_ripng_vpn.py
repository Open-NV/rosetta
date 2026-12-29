"""Keep the managed RIPng instance, service VPNs and global mode independent."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.audit import audit
from opennv_rosetta.references import check_references
from opennv_rosetta.rip import render
from opennv_rosetta.rip import validate as validate_rip

MANAGED = "iosxe_sdwan"
MODE = "ipv6 rip vrf-mode enable\n"
PROCESS = "ipv6 router rip sdwan\n"
AF = " address-family ipv6 vrf 10\n exit-address-family\n"
PORT = "interface GigabitEthernet2\n ipv6 rip sdwan enable\n"
FULL = MODE + PROCESS + AF + AF.replace("10", "513") + PORT


def test_vpn_scope_and_dependencies():
    candidate = parse(MANAGED, FULL)
    rip = candidate[ROOT]["rip"]
    assert rip["ripng-vrf-mode"] is True
    assert rip["rip-process"] == [
        {
            "id": "sdwan",
            "vrf": "default",
            "syntax": "ripng",
            "family": "ipv6",
            "service-vpn": [10, 513],
            "rip-interface": [{"name": "GigabitEthernet2", "enabled": True}],
        }
    ]
    assert render(MANAGED, rip) == FULL
    assert parse(MANAGED, translate(MANAGED, candidate)) == candidate
    assert parse(MANAGED, FULL.replace(" exit-address-family\n", "")) == candidate
    report = check_device(MANAGED, FULL).candidate
    assert report.round_trip and not report.passed
    assert "managed-ripng-release-vpn-and-policy-review-required" in report.issues
    assert {i.code for i in report.unresolved} == {"ripng-service-vpn"}
    assert check_references(candidate, implicit_vrfs=("10",))
    assert not check_references(candidate, implicit_vrfs=("10", "513"))
    assert audit(MANAGED, FULL).input_status == "context-dependent"


@pytest.mark.parametrize("state", [True, False])
def test_explicit_mode_without_process(state):
    native = ("" if state else "no ") + MODE
    candidate = parse(MANAGED, native)
    assert candidate == {ROOT: {"rip": {"profile": MANAGED, "ripng-vrf-mode": state}}}
    assert parse(MANAGED, translate(MANAGED, candidate)) == candidate
    assert "ripng-vrf-mode" not in parse(MANAGED, PROCESS)[ROOT]["rip"]
    assert parse(MANAGED, native + PROCESS) != parse(MANAGED, PROCESS)
    with pytest.raises(ConfigError):
        parse("iosxe", native)


@pytest.mark.parametrize("value", [0, 1, None, "false", [], {}])
def test_mode_must_be_an_explicit_boolean(value):
    with pytest.raises(ConfigError):
        validate_rip({"profile": MANAGED, "ripng-vrf-mode": value})


@pytest.mark.parametrize(
    "invalid",
    [
        PROCESS + AF,
        "no " + MODE + PROCESS + AF,
        MODE * 2,
        MODE + "no " + MODE,
        MODE + PROCESS + AF * 2,
        MODE + PROCESS + " exit-address-family\n",
        MODE + PROCESS + AF + " exit-address-family\n",
        MODE + PROCESS + AF + "  redistribute static\n",
        MODE + PROCESS + AF.replace("ipv6", "ipv4"),
        MODE + PROCESS + AF.replace(" exit-address-family", "  default-information originate"),
        MODE + PROCESS + " address-family ipv6\n",
        MODE + PROCESS.replace("sdwan", "PARTNER") + AF,
        PROCESS + PORT.replace("sdwan", "PARTNER"),
        PROCESS.replace("sdwan", "PARTNER") + PORT,
        PROCESS + PORT + " ipv6 rip sdwan metric-offset 1\n" * 2,
        PROCESS + PORT + " ipv6 rip sdwan summary-address 2001:db8::/32\n" * 2,
    ],
)
def test_no_invented_scope_or_unmodeled_children(invalid):
    with pytest.raises(ConfigError):
        parse(MANAGED, invalid)


@pytest.mark.parametrize("bad", ["0", "01", "512", "65531", "65535", "999999", "-1", "red"])
def test_invalid_service_vpn_tokens(bad):
    with pytest.raises(ConfigError):
        parse(MANAGED, MODE + PROCESS + AF.replace("10", bad))


@pytest.mark.parametrize(
    "bad", [[], True, [False], [0], [512], ["1"], [65531], [1, 1], [None], [{}]]
)
def test_invalid_service_vpn_models(bad):
    model = parse(MANAGED, FULL)
    rip = model[ROOT]["rip"]
    rip["rip-process"][0]["service-vpn"] = bad
    with pytest.raises(ConfigError):
        render(MANAGED, rip)
    with pytest.raises(ConfigError):
        validate(model)


def test_mode_and_address_families_cannot_leak_into_other_processes():
    native = "router rip\n version 2\n" + FULL
    m = parse(MANAGED, native)
    assert parse(MANAGED, translate(MANAGED, m)) == m
    r4, r6 = m[ROOT]["rip"]["rip-process"]
    assert r4["family"] == "ipv4" and "service-vpn" not in r4
    r4["service-vpn"] = r6.pop("service-vpn")
    with pytest.raises(ConfigError):
        validate_rip(m[ROOT]["rip"])
    with pytest.raises(ConfigError):
        validate(m)
