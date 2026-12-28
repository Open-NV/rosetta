"""Managed CSC-CE parsing must not imply provider peer or controller delivery."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.mpls import interface_lines
from opennv_rosetta.references import check_references

PLATFORM = "iosxe_sdwan"
CASE = next(
    row
    for row in json.loads(
        (Path(__file__).parents[2] / "fixtures/research/iosxe_sdwan.json").read_text()
    )
    if row["id"] == "iosxe-sdwan-csc-mpls-forwarding"
)
NATIVE = CASE["native"]


def test_csc_projection():
    model = parse(PLATFORM, NATIVE)
    data = model[ROOT]["mpls"]
    assert data == {
        "profile": PLATFORM,
        "vpnv4-per-vrf": True,
        "vpnv6-per-vrf": True,
        "label-range": {
            "dynamic-start": 100000,
            "dynamic-end": 1048575,
            "static-start": 16,
            "static-end": 99,
        },
        "interface": [{"name": "GigabitEthernet2", "bgp-forwarding": True}],
    }
    assert not check_references(model)
    assert interface_lines(PLATFORM, "GigabitEthernet2", data) == ["mpls bgp forwarding"]
    assert parse(PLATFORM, translate(PLATFORM, model)) == model
    assert (
        "sdwan-csc-provider-peer-and-manager-review-required"
        in check_device(PLATFORM, NATIVE).candidate.issues
    )
    for dst in ("ios", "iosxe", "iosxr", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(dst, model)
    model[ROOT].pop("interfaces")
    assert {issue.code for issue in check_references(model)} == {"mpls-interface"}


@pytest.mark.parametrize(
    "line",
    [
        "mpls label mode all-vrfs protocol bgp-vpnv4 per-vrf",
        "mpls label mode all-vrfs protocol bgp-vpnv6 per-vrf",
        "mpls label range 100000 1048575 static 16 99",
        "interface GigabitEthernet3\n ip address 192.0.2.5 255.255.255.252\n mpls bgp forwarding",
    ],
)
def test_independent_managed_csc_fragments(line):
    model = parse(PLATFORM, line + "\n")
    assert parse(PLATFORM, translate(PLATFORM, model)) == model
    with pytest.raises(ConfigError):
        parse("iosxe", line + "\n")


@pytest.mark.parametrize(
    "native",
    [
        NATIVE.replace("16 99", "15 99"),
        NATIVE.replace("16 99", "100 99"),
        NATIVE.replace("16 99", "16 100000"),
        NATIVE.replace("100000 1048575", "1048576 1048577"),
        NATIVE.replace("100000 1048575", "1000 999"),
        NATIVE.replace(" bgp forwarding", " ip"),
        NATIVE.replace(" mpls bgp forwarding", " vrf forwarding 61\n mpls bgp forwarding"),
        NATIVE.replace("GigabitEthernet2", "Loopback10"),
        NATIVE.replace(" bgp-vpnv6", " bgp-vpnv4"),
        NATIVE + " mpls bgp forwarding\n",
        "mpls bgp forwarding\n",
        "mpls label protocol ldp\n",
    ],
)
def test_malformed_managed_csc(native):
    with pytest.raises(ConfigError):
        parse(PLATFORM, native)


@pytest.mark.parametrize(
    "key,value",
    [("ldp-enabled", True), ("vpnv4-per-vrf", False), ("label-range", {}), ("interface", [])],
)
def test_fail_closed_managed_mpls_shape(key, value):
    model = parse(PLATFORM, NATIVE)
    model[ROOT]["mpls"][key] = value
    with pytest.raises(ConfigError):
        validate(model)
