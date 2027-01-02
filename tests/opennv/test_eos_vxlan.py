"""EOS VXLAN, VARP, EVPN ESI, and MAC-VRF typed projection tests."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.eos_vxlan import (
    Projection,
    bgp_lines,
    interface_lines,
    interface_names,
    render_definitions,
    validate,
)
from opennv_rosetta.native import inspect

RESEARCH = {
    row["id"]: row
    for row in json.loads((Path(__file__).parents[2] / "fixtures/research/eos.json").read_text())
}
CASES = [
    RESEARCH[name]
    for name in ("eos-vxlan-static-her", "eos-evpn-mac-vrf-varp", "eos-evpn-esi-single-active")
]


def project(native):
    projection = Projection("eos")
    for statement in inspect("eos", native).statements:
        projection.consume(statement)
    return projection.data()


def test_documented_cases_project_and_render_owned_commands():
    for case in CASES:
        data = project(case["native"])
        validate(data)
        assert data["profile"] == "eos"
        for name in interface_names(data):
            assert all(
                isinstance(line, str) and not line.startswith("interface ")
                for line in interface_lines("eos", name, data)
            )
        assert (
            render_definitions("eos", data).endswith("\n")
            if "virtual-router-mac" in data
            else render_definitions("eos", data) == ""
        )
        assert all(not line.startswith("router bgp ") for line in bgp_lines(data))


def test_static_flood_default_and_vlan_flood_round_trip():
    native = """interface Vxlan1
 vxlan source-interface Loopback0
 vxlan flood vtep 192.0.2.21 192.0.2.22
 vxlan vlan 120 vni 10120
 vxlan vlan 120 flood vtep 192.0.2.23
"""
    data = project(native)
    assert data["vxlan-interface"][0]["flood-vtep"] == ["192.0.2.21", "192.0.2.22"]
    assert data["vxlan-interface"][0]["vlan-flood"] == [{"vlan": 120, "vtep": ["192.0.2.23"]}]
    emitted = ["interface Vxlan1", *[" " + line for line in interface_lines("eos", "Vxlan1", data)]]
    assert project("\n".join(emitted) + "\n") == data


def test_omitted_redistribute_learned_is_not_added():
    data = project(CASES[1]["native"])
    del data["bgp-vlan"][0]["redistribute-learned"]
    assert bgp_lines(data) == ["vlan 120", " rd 192.0.2.20:120", " route-target both 64512:10120"]


def test_only_vlan_mac_vrf_policy_is_emitted_below_bgp():
    data = project(CASES[1]["native"])
    assert bgp_lines(data) == [
        "vlan 120",
        " rd 192.0.2.20:120",
        " route-target both 64512:10120",
        " redistribute learned",
    ]


@pytest.mark.parametrize(
    "native",
    [
        CASES[0]["native"].replace("vni 10120", "vni 16777216"),
        CASES[0]["native"].replace("udp-port 4789", "udp-port 80"),
        CASES[0]["native"].replace("vlan 120", "vlan 4095"),
        CASES[0]["native"].replace("192.0.2.21 192.0.2.22", "192.0.2.21 192.0.2.21"),
        CASES[0]["native"].replace("vlan 120 flood", "vlan 121 flood"),
        CASES[1]["native"].replace(
            "route-target both 64512:10120",
            "route-target import 64512:10120\n  route-target import 64512:10120",
        ),
        CASES[1]["native"].replace("rd 192.0.2.20:120", "rd bad"),
        CASES[2]["native"].replace("00aa:bbbb:cccc:dddd:eeee", "00aa:bbbb:cccc:dddd:eeeg"),
        CASES[2]["native"].replace(
            "route-target import 12:23:34:45:56:67", "route-target import bad"
        ),
    ],
)
def test_invalid_native_is_rejected(native):
    with pytest.raises(ConfigError):
        project(native)


def test_duplicate_vlan_vni_and_esi_bindings_rejected():
    with pytest.raises(ConfigError):
        project(CASES[0]["native"] + " vxlan vlan 121 vni 10120\n")
    with pytest.raises(ConfigError):
        project(CASES[2]["native"] + CASES[2]["native"])
    with pytest.raises(ConfigError):
        project(
            CASES[2]["native"].replace(
                "evpn ethernet-segment\n", "evpn ethernet-segment\n evpn ethernet-segment\n"
            )
        )


def test_unknown_esi_mode_is_not_consumed():
    projection = Projection("eos")
    statement = next(
        item
        for item in inspect(
            "eos",
            CASES[2]["native"].replace(" redundancy single-active\n", " redundancy all-active\n"),
        ).statements
        if item.command == "redundancy all-active"
    )
    assert projection.consume(statement) is False


def test_cross_profile_and_bad_direct_models_rejected():
    data = project(CASES[0]["native"])
    with pytest.raises(ConfigError):
        interface_lines("nxos", "Vxlan1", data)
    data["vxlan-interface"][0]["udp-port"] = True
    with pytest.raises(ConfigError):
        validate(data)


def test_vxlan_interface_header_is_canonicalized():
    data = project("interface VXLAN1\n vxlan source-interface Loopback0\n")
    assert interface_names(data) == {"Vxlan1"}
    assert interface_lines("eos", "vxlan1", data) == ["vxlan source-interface Loopback0"]


def test_varp_supports_multiple_virtual_addresses_per_svi():
    native = CASES[1]["native"].replace(
        " ip virtual-router address 192.0.2.1\ninterface Vxlan1",
        " ip virtual-router address 192.0.2.1\n ip virtual-router address 192.0.2.3\ninterface Vxlan1",
    )
    data = project(native)
    rows = [row for row in data["virtual-router-address"] if row["interface"] == "Vlan120"]
    assert [row["address"] for row in rows] == ["192.0.2.1", "192.0.2.3"]
