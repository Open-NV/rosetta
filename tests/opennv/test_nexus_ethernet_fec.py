"""FEC is a port request. Even a pair comparison leaves the PHY untested."""

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.ethernet_pair import check_ethernet_pair
from opennv_rosetta.model import ROOT

MODES = ("auto", "fc-fec", "off", "rs-cons16", "rs-fec", "rs-ieee")


def port(mode, number=1):
    return f"interface Ethernet1/{number}\n negotiate auto 25000\n fec {mode}\n"


@pytest.mark.parametrize("mode", MODES)
def test_nexus_fec_request_is_explicit(mode):
    native = port(mode)
    model = parse("nxos", native)
    settings = model[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]
    assert settings == {
        "profile": "nxos",
        "autonegotiation": True,
        "speed-mbps": 25000,
        "fec": mode,
    }
    assert parse("nxos", translate("nxos", model)) == model
    assert "ethernet-port-and-peer-review-required" in check_device("nxos", native).candidate.issues
    settings["fec"] = "open"
    with pytest.raises(ConfigError):
        translate("nxos", model)


@pytest.mark.parametrize("first", MODES)
@pytest.mark.parametrize("second", MODES)
def test_same_platform_pair_comparison_respects_automatic_choice(first, second):
    result = check_ethernet_pair("nxos", port(first), "nxos", port(second, 2))
    assert "physical-link-and-negotiated-state-unverified" in result.reviews
    assert "speed-mbps" in result.compared
    if "auto" in (first, second):
        assert "fec-compatibility-unverified" in result.reviews
        assert "fec" not in result.compared
    else:
        assert "fec" in result.compared
        assert ("fec-mismatch" in result.issues) == (first != second)


@pytest.mark.parametrize(
    "bad",
    [
        "rs",
        "none",
        "standard",
        "open",
        "rs-ieee extra",
        "fc-fec\n fec auto",
        "off\n fec off",
        "AUTO",
    ],
)
def test_nexus_rejects_cross_vendor_or_conflicting_modes(bad):
    with pytest.raises(ConfigError):
        parse("nxos", port(bad))


@pytest.mark.parametrize(
    "os,interface",
    [
        ("iosxe", "GigabitEthernet1/0/1"),
        ("iosxr", "HundredGigE0/0/0/1"),
        ("eos", "Ethernet1"),
        ("nxos", "port-channel11"),
    ],
)
def test_explicit_nexus_values_do_not_leak_to_other_targets(os, interface):
    with pytest.raises(ConfigError):
        parse(os, f"interface {interface}\n fec rs-cons16\n")
