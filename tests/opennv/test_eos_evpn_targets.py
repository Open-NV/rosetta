"""Directional route-target coverage for EOS per-VLAN MAC-VRFs."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.eos_vxlan import Projection, bgp_lines
from opennv_rosetta.native import inspect


def project(native):
    projection = Projection("eos")
    for statement in inspect("eos", native).statements:
        projection.consume(statement)
    return projection.data()


def native_vlan(vlan, settings):
    return f"router bgp 64512\n vlan {vlan}\n" + "".join(f"  {line}\n" for line in settings)


def round_trip(vlan, settings):
    data = project(native_vlan(vlan, settings))
    rendered = bgp_lines(data)
    assert project(native_vlan(vlan, rendered[1:])) == data
    return data, rendered


def test_directional_targets_and_rd_round_trip_without_cross_vlan_leakage():
    native = """router bgp 64512
 vlan 120
  rd 192.0.2.20:120
  route-target import 64512:120
  route-target import 64512:121
  route-target export 64512:220
  redistribute learned
 vlan 130
  rd 192.0.2.20:130
  route-target import 64512:130
  route-target export 64512:230
"""
    data = project(native)
    assert data["bgp-vlan"] == [
        {
            "vlan": 120,
            "rd": "192.0.2.20:120",
            "import-target": ["64512:120", "64512:121"],
            "export-target": ["64512:220"],
            "redistribute-learned": True,
        },
        {
            "vlan": 130,
            "rd": "192.0.2.20:130",
            "import-target": ["64512:130"],
            "export-target": ["64512:230"],
        },
    ]
    rendered = bgp_lines(data)
    assert rendered == [
        "vlan 120",
        " rd 192.0.2.20:120",
        " route-target import 64512:120",
        " route-target import 64512:121",
        " route-target export 64512:220",
        " redistribute learned",
        "vlan 130",
        " rd 192.0.2.20:130",
        " route-target import 64512:130",
        " route-target export 64512:230",
    ]
    emitted = "router bgp 64512\n" + "".join(f" {line}\n" for line in rendered)
    assert project(emitted) == data


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        (
            ["rd 64512:120", "route-target import 64512:120"],
            ["vlan 120", " rd 64512:120", " route-target import 64512:120"],
        ),
        (
            ["rd 64512:120", "route-target export 64512:220"],
            ["vlan 120", " rd 64512:120", " route-target export 64512:220"],
        ),
        (
            ["rd 64512:120", "route-target both 64512:120"],
            ["vlan 120", " rd 64512:120", " route-target both 64512:120"],
        ),
    ],
)
def test_one_sided_and_legacy_targets_round_trip(settings, expected):
    data, rendered = round_trip(120, settings)
    assert rendered == expected
    assert data["bgp-vlan"][0]["rd"] == "64512:120"


def test_identical_single_import_and_export_normalize_to_legacy_both():
    data, rendered = round_trip(
        120,
        ["rd 64512:120", "route-target import 64512:120", "route-target export 64512:120"],
    )
    assert rendered == ["vlan 120", " rd 64512:120", " route-target both 64512:120"]
    assert data["bgp-vlan"][0]["route-target"] == "64512:120"


@pytest.mark.parametrize(
    "settings",
    [
        ["rd 64512:120", "route-target import"],
        ["rd 64512:120", "route-target export not-a-target"],
        ["rd 64512:120", "route-target import 64512:120", "route-target import 64512:120"],
        ["rd 64512:120", "route-target export 64512:220", "route-target export 64512:220"],
        ["rd 64512:120", "route-target both 64512:120", "route-target both 64512:120"],
    ],
)
def test_malformed_or_duplicate_target_rows_are_rejected(settings):
    with pytest.raises(ConfigError):
        project(native_vlan(120, settings))
