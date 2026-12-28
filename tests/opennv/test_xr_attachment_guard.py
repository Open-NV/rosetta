"""IOS XR bridge attachment MAC limiting, DAI, and IP source guard."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.native import inspect
from opennv_rosetta.xr_services import Projection, render, validate

NATIVE = """l2vpn
 bridge group LAB-SECURITY
  bridge-domain CLIENTS
   interface HundredGigE0/0/0/1.100
    mac
     limit
      maximum 32
      action no-flood
      notification none
    dynamic-arp-inspection
     logging
     address-validation
      src-mac
      dst-mac
      ipv4
    ip-source-guard
     logging
"""


def project(native=NATIVE):
    projection = Projection("iosxr")
    for statement in inspect("iosxr", native).statements:
        projection.consume(statement)
    data = projection.data()
    validate(data)
    return data


def test_integrated_yang_parse_translate_round_trip():
    base = """interface TenGigE0/0/0/1.100 l2transport
 encapsulation untagged
l2vpn
 bridge group LAB-SECURITY
  bridge-domain CLIENTS
   interface TenGigE0/0/0/1.100
"""
    full = (
        base
        + """    mac
     limit
      maximum 32
      action no-flood
      notification none
    dynamic-arp-inspection
     logging
     address-validation
      src-mac
      dst-mac
      ipv4
    ip-source-guard
     logging
"""
    )
    cfg = parse("iosxr", full)
    assert (
        cfg[ROOT]["xr-services"]["ethernet-service"][0]["attachment-security"]["mac-limit"][
            "maximum"
        ]
        == 32
    )
    assert parse("iosxr", translate("iosxr", cfg)) == cfg


def test_attachment_security_round_trip_and_scope():
    data = project()
    row = data["ethernet-service"][0]
    assert row["attachment-security"] == {
        "mac-limit": {"maximum": 32, "action": "no-flood", "notification": "none"},
        "dynamic-arp-inspection": {
            "logging": True,
            "address-validation": {"src-mac": True, "dst-mac": True, "ipv4": True},
        },
        "ip-source-guard": {"logging": True},
    }
    rendered = render("iosxr", data)
    assert rendered == NATIVE
    assert project(rendered) == data


@pytest.mark.parametrize(
    "native",
    [
        NATIVE.replace("maximum 32", "maximum 0"),
        NATIVE.replace("maximum 32", "maximum 512001"),
        NATIVE.replace("action no-flood", "action drop"),
        NATIVE.replace("notification none", "notification syslog"),
        NATIVE.replace("maximum 32\n", ""),
        NATIVE.replace("src-mac", "source-mac"),
        NATIVE.replace(
            "     logging\n     address-validation", "     disable\n     address-validation"
        ),
        NATIVE + "     src-mac\n",
    ],
)
def test_invalid_attachment_security_rejected(native):
    with pytest.raises(ConfigError):
        project(native)


def test_duplicate_mac_limit_leaf_rejected():
    with pytest.raises(ConfigError):
        project(NATIVE.replace("maximum 32\n", "maximum 32\n      maximum 33\n"))


def test_security_requires_an_existing_bridge_attachment():
    projection = Projection("iosxr")
    statements = inspect("iosxr", NATIVE).statements
    for statement in statements:
        if statement.command == "interface HundredGigE0/0/0/1.100":
            continue
        projection.consume(statement)
    assert projection.data() is None


def test_mac_limit_is_validated_in_direct_model():
    data = project()
    data["ethernet-service"][0]["attachment-security"]["mac-limit"]["maximum"] = True
    with pytest.raises(ConfigError):
        validate(data)


def test_unrelated_bridge_commands_are_not_consumed():
    projection = Projection("iosxr")
    for statement in inspect("iosxr", NATIVE).statements:
        if statement.command == "split-horizon group":
            assert projection.consume(statement) is False


def test_orphan_mac_header_is_rejected():
    projection = Projection("iosxr")
    orphan = "l2vpn\n bridge group LAB\n  bridge-domain BD\n   interface HundredGigE0/0/0/1.100\n    mac\n"
    for statement in inspect("iosxr", orphan).statements:
        projection.consume(statement)
    with pytest.raises(ConfigError):
        projection.data()


def test_duplicate_mac_header_is_rejected():
    duplicate = NATIVE.replace("    mac\n", "    mac\n    mac\n")
    with pytest.raises(ConfigError):
        project(duplicate)


def test_long_or_zero_padded_mac_limit_is_rejected():
    for value in ("00032", "999999999999999999999"):
        with pytest.raises(ConfigError):
            project(NATIVE.replace("maximum 32", "maximum " + value))
