from __future__ import annotations

import pytest

from opennv_rosetta.eos_l2_forwarding import Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect

NATIVE = (
    "l2-protocol\n"
    "   forwarding profile LAB-MACSEC-FWD\n"
    "      macsec tagged forward\n"
    "interface Ethernet1/1\n"
    "   l2-protocol forwarding profile LAB-MACSEC-FWD\n"
)
EXPECTED = {
    "profile": "eos",
    "forwarding-profile": {
        "name": "LAB-MACSEC-FWD",
        "macsec-frame": {"tagging": "tagged", "action": "forward"},
    },
    "attachment": {"interface": "Ethernet1/1", "profile": "LAB-MACSEC-FWD"},
}


def project(text):
    projection = Projection()
    residual = [
        statement
        for statement in inspect("eos", text).statements
        if not projection.consume(statement)
    ]
    return projection.data(), residual


def test_documented_tagged_macsec_forwarding_profile_round_trips():
    data, residual = project(NATIVE)
    assert [s.command for s in residual] == ["interface Ethernet1/1"]
    assert data == EXPECTED
    assert project(render("eos", data))[0] == data


def test_documented_ethernet_subinterface_attachment_round_trips():
    data = {**EXPECTED, "attachment": {"interface": "Ethernet2/1.100", "profile": "LAB-MACSEC-FWD"}}
    assert project(render("eos", data))[0] == data


@pytest.mark.parametrize(
    "text",
    [
        # Historical example omitted the required global l2-protocol context
        # and contained an extra exit before the interface stanza.
        "forwarding profile LAB-MACSEC-FWD\n macsec tagged forward\n exit\n exit\n"
        "interface Ethernet1/1\n l2-protocol forwarding profile LAB-MACSEC-FWD\n",
        NATIVE.replace("macsec tagged forward", "macsec untagged forward"),
        NATIVE.replace("macsec tagged forward", "macsec all forward"),
        NATIVE.replace(
            "macsec tagged forward\n", "macsec tagged forward\n      lldp tagged forward\n"
        ),
        NATIVE.replace(
            "profile LAB-MACSEC-FWD\n", "profile LAB-MACSEC-FWD\n   forwarding profile OTHER\n"
        ),
        NATIVE.replace("LAB-MACSEC-FWD\n", "OTHER\n", 1),
        NATIVE.replace("interface Ethernet1/1", "interface Port-Channel1"),
        NATIVE + "interface Ethernet3/1\n   l2-protocol forwarding profile LAB-MACSEC-FWD\n",
    ],
)
def test_incomplete_unsupported_or_conflicting_native_forms_fail_closed(text):
    projection = Projection()
    with pytest.raises(ConfigError):
        for statement in inspect("eos", text).statements:
            projection.consume(statement)
        projection.data()


@pytest.mark.parametrize(
    "data",
    [
        {**EXPECTED, "attachment": {"interface": "Ethernet1/1", "profile": "OTHER"}},
        {
            **EXPECTED,
            "forwarding-profile": {
                "name": "bad name",
                "macsec-frame": {"tagging": "tagged", "action": "forward"},
            },
        },
        {
            **EXPECTED,
            "forwarding-profile": {
                "name": "LAB-MACSEC-FWD",
                "macsec-frame": {"tagging": "untagged", "action": "forward"},
            },
        },
        {
            **EXPECTED,
            "forwarding-profile": {
                "name": "LAB-MACSEC-FWD",
                "macsec-frame": {"tagging": "tagged", "action": "drop"},
            },
        },
        {**EXPECTED, "mka": {"profile": "LAB"}},
    ],
)
def test_model_rejects_unapproved_or_mka_conflated_fields(data):
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize("name", ["Ethernet1/1", "Ethernet2/1.100"])
def test_tcam_dependency_and_shared_port_roundtrip(name):
    from opennv_rosetta import ROOT, check_device, parse, translate

    native = NATIVE.replace("interface Ethernet1/1", f"interface {name}\n   description LAB")
    model = parse("eos", native)
    assert model[ROOT]["interfaces"]["interface"][0]["config"]["description"] == "LAB"
    rendered = translate("eos", model)
    assert rendered.count("interface " + name + "\n") == 1
    assert parse("eos", rendered) == model
    result = check_device("eos", native).candidate
    assert {r.code for r in result.unresolved} == {"eos-l2-protocol-external-tcam-profile"}
    assert "eos-macsec-frame-forwarding-tcam-and-port-review-required" in result.issues
    assert "macsec" not in model[ROOT]
    with pytest.raises(ConfigError):
        translate("iosxe", model)
