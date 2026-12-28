"""Tests for the bounded VyOS Ethernet EAPOL supplicant projection."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.vyos_eapol import Projection, render, validate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "fixtures/research/vyos.json"


def _projection(native):
    projection = Projection("vyos")
    for line in native.splitlines():
        fields = tuple(line.split())
        assert projection.consume(SimpleNamespace(fields=fields))
    return projection.data()


def test_synthetic_research_cases_round_trip():
    cases = [
        row
        for row in json.loads(CASES.read_text(encoding="utf-8"))
        if row["id"].startswith("vyos-eapol-")
    ]
    assert len(cases) >= 7
    for case in cases:
        data = _projection(case["native"])
        validate(data)
        native = render("vyos", data)
        assert _projection(native) == data
        assert require_valid(native).valid


def test_ca_and_client_references_render_canonically():
    data = _projection(
        "set interfaces ethernet eth0 eapol certificate LAB-CLIENT\n"
        "set interfaces ethernet eth0 eapol ca-certificate LAB-CA"
    )
    assert data == {
        "profile": "vyos",
        "ethernet-eapol": [
            {"interface": "eth0", "ca-certificate": ["LAB-CA"], "certificate": "LAB-CLIENT"}
        ],
    }
    assert render("vyos", data) == (
        "set interfaces ethernet eth0 eapol ca-certificate LAB-CA\n"
        "set interfaces ethernet eth0 eapol certificate LAB-CLIENT\n"
    )
    assert require_valid(render("vyos", data)).valid


def test_multiple_ca_references_and_interfaces_preserve_port_ownership_and_order():
    data = _projection(
        "set interfaces ethernet eth1 eapol ca-certificate LAB-ETH1-ROOT\n"
        "set interfaces ethernet eth0 eapol ca-certificate DST_Root_CA_X3\n"
        "set interfaces ethernet eth0 eapol ca-certificate LAB-INTERMEDIATE\n"
        "set interfaces ethernet eth1 eapol certificate LAB-ETH1-CLIENT\n"
        "set interfaces ethernet eth0 eapol certificate LAB-ETH0-CLIENT"
    )
    assert data["ethernet-eapol"] == [
        {
            "interface": "eth0",
            "ca-certificate": ["DST_Root_CA_X3", "LAB-INTERMEDIATE"],
            "certificate": "LAB-ETH0-CLIENT",
        },
        {
            "interface": "eth1",
            "ca-certificate": ["LAB-ETH1-ROOT"],
            "certificate": "LAB-ETH1-CLIENT",
        },
    ]
    native = render("vyos", data)
    assert native == (
        "set interfaces ethernet eth0 eapol ca-certificate DST_Root_CA_X3\n"
        "set interfaces ethernet eth0 eapol ca-certificate LAB-INTERMEDIATE\n"
        "set interfaces ethernet eth0 eapol certificate LAB-ETH0-CLIENT\n"
        "set interfaces ethernet eth1 eapol ca-certificate LAB-ETH1-ROOT\n"
        "set interfaces ethernet eth1 eapol certificate LAB-ETH1-CLIENT\n"
    )
    assert require_valid(native).valid
    assert _projection(native) == data


@pytest.mark.parametrize(
    "native",
    [
        "set interfaces ethernet eth0 eapol passphrase TOPSECRET",
        "set interfaces ethernet eth0 eapol identity host.example",
        "set interfaces ethernet eth0 eapol certificate LAB-CLIENT extra",
        "set interfaces ethernet eth0 eapol certificate ../client",
        "set interfaces ethernet ethernet0 eapol ca-certificate LAB-CA",
        "set interfaces ethernet eth0 eapol unknown value",
        "set interfaces ethernet eth0 eapol certificate LAB-CLIENT\n"
        "set interfaces ethernet eth0 eapol certificate LAB-OTHER",
        "set interfaces ethernet eth0 eapol ca-certificate LAB-CA\n"
        "set interfaces ethernet eth0 eapol ca-certificate LAB-CA",
    ],
)
def test_unsafe_or_conflicting_commands_fail_closed(native):
    projection = Projection("vyos")
    with pytest.raises(ConfigError):
        for line in native.splitlines():
            projection.consume(SimpleNamespace(fields=tuple(line.split())))
        projection.data()


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "vyos", "ethernet-eapol": [{"interface": "eth0", "passphrase": "x"}]},
        {"profile": "vyos", "ethernet-eapol": [{"interface": "eth0", "identity": "host"}]},
        {"profile": "vyos", "ethernet-eapol": [{"interface": "eth0"}]},
        {"profile": "vyos", "ethernet-eapol": [{"interface": "eth0", "certificate": "bad name"}]},
        {
            "profile": "vyos",
            "ethernet-eapol": [{"interface": "eth0", "ca-certificate": "CA"}],
            "other": True,
        },
    ],
)
def test_external_data_is_strict(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_other_configuration_scope_is_not_consumed():
    projection = Projection("vyos")
    assert not projection.consume(
        SimpleNamespace(
            fields=("set", "interfaces", "bonding", "bond0", "eapol", "certificate", "X")
        )
    )
    assert not projection.consume(SimpleNamespace(fields=("set", "service", "ssh", "port", "22")))
