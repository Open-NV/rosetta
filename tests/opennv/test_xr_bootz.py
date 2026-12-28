"""Configuration and stored Bootz settings never invoke provisioning."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.model import validate
from opennv_rosetta.references import check_references

SERVER = "bootz-server ip 192.0.2.60 port 5000 trust-anchor /misc/disk1/ztp.cert"
CONTEXT = "ztp bootz\n vrf LAB\n interface MgmtEth 0/RP0/CPU0/0\n!\n"


@pytest.mark.parametrize("address", ["192.0.2.60", "2001:db8::60", "server.example.org"])
def test_stored_form_normalizes_only_inert_server_action(address):
    server = SERVER.replace("192.0.2.60", address)
    command = "ztp " + server + "\n"
    observed = f"ztp\n {server} action none\n!\n"
    model = parse("iosxr", command)
    assert model == parse("iosxr", observed)
    assert translate("iosxr", model) == command
    assert model[ROOT]["xr-bootz"]["server"] == {
        "host": address,
        "port": 5000,
        "trust-anchor": "/misc/disk1/ztp.cert",
    }
    result = check_device("iosxr", command, readback=observed)
    assert result.comparison == "equivalent-model"
    assert "xr-bootz-trust-and-provisioning-review-required" in result.candidate.issues
    assert not result.passed_offline_checks
    for platform in ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(platform, model)


def test_bootz_management_vrf_and_interface_must_match():
    def codes(stanza):
        return {i.code for i in check_references(parse("iosxr", stanza + CONTEXT))}

    assert codes("") == {"xr-bootz-interface", "xr-bootz-vrf"}
    vrf = "vrf LAB\n!\n"
    interface = "interface MgmtEth0/RP0/CPU0/0\n description lab\n"
    assert codes(vrf + interface) == {"xr-bootz-interface-vrf"}
    assert codes(vrf + interface + " vrf LAB\n!\n") == set()
    assert parse("iosxr", CONTEXT) == parse("iosxr", CONTEXT.replace("MgmtEth ", "MgmtEth"))


@pytest.mark.parametrize(
    "bad",
    [
        "ztp",
        "ztp bootz",
        "ztp initiate",
        "ztp clean",
        "ztp bootz\n vrf LAB",
        CONTEXT + CONTEXT,
        CONTEXT.replace("MgmtEth", "Serial"),
        CONTEXT.replace(" vrf LAB", " vrf LAB\n vrf LAB"),
        "ztp " + SERVER + "\nztp " + SERVER,
        "ztp\n " + SERVER + " action initiate",
        "ztp " + SERVER + " action none",
        "ztp " + SERVER.replace("5000", "0"),
        "ztp " + SERVER.replace("5000", "65536"),
        "ztp " + SERVER.replace("192.0.2.60", "192.0.2.260"),
        "ztp " + SERVER.replace("192.0.2.60", "https://example.org"),
        "ztp " + SERVER.replace("192.0.2.60", "one..two.example.org"),
        "ztp " + SERVER.replace("ztp.cert", "../ca.cert"),
        "ztp " + SERVER.replace("ztp.cert", "ztp.key"),
    ],
)
def test_unsupported_bootz_action_scope_or_identifiers(bad):
    with pytest.raises(ConfigError):
        parse("iosxr", bad)


@pytest.mark.parametrize(
    ("leaf", "value"),
    [
        ("trust-anchor", "/misc/disk1/ca.cert\nztp initiate"),
        ("port", True),
        ("host", "not a host"),
        ("password", "unused"),
    ],
)
def test_direct_candidate_validation(leaf, value):
    model = parse("iosxr", "ztp " + SERVER)
    model[ROOT]["xr-bootz"]["server"][leaf] = value
    with pytest.raises(ConfigError):
        validate(model)
