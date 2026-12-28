from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.xr_mstp import Projection, render, validate

EDGE = """spanning-tree mst EDGE-LAB
 interface HundredGigE0/0/0/2
  portfast
  portfast bpduguard
"""


GUARDS = """spanning-tree mst EDGE-LAB
 interface GigabitEthernet0/0/0/1
  guard root
  guard topology-change
 interface Bundle-Ether12
  portfast bpduguard
"""


def project(native: str) -> dict:
    projection = Projection("iosxr")
    for statement in inspect("iosxr", native).statements:
        if not projection.consume(statement):
            raise ConfigError("Unconsumed XR MSTP test command")
    data = projection.data()
    assert data is not None
    return data


def test_xr_8000_research_case_parses_and_renders():
    cases = json.loads((Path(__file__).parents[2] / "fixtures/hardware/iosxr.json").read_text())
    case = next(row for row in cases if row["id"] == "iosxr-8000-mstp-edge-bpduguard")
    data = project(case["native"])
    port = data["xr-mstp-instance"][0]["xr-mstp-port"][0]
    assert port == {
        "interface-name": "HundredGigE0/0/0/2",
        "portfast": True,
        "bpduguard": True,
    }
    assert project(render("iosxr", data)) == data


def test_root_and_topology_change_guards_and_bundle_port_are_supported():
    data = project(GUARDS)
    ports = data["xr-mstp-instance"][0]["xr-mstp-port"]
    assert ports[0] == {
        "interface-name": "GigabitEthernet0/0/0/1",
        "root-guard": True,
        "topology-change-guard": True,
    }
    assert ports[1] == {"interface-name": "Bundle-Ether12", "portfast": True, "bpduguard": True}
    assert project(render("iosxr", data)) == data


def test_empty_mstp_header_and_unscoped_port_are_rejected():
    projection = Projection("iosxr")
    for statement in inspect("iosxr", "spanning-tree mst EMPTY\n").statements:
        assert projection.consume(statement)
    with pytest.raises(ConfigError):
        projection.data()
    with pytest.raises(ConfigError):
        project("spanning-tree mst EDGE-LAB\n interface HundredGigE0/0/0/2\n")


@pytest.mark.parametrize(
    "native",
    [
        EDGE.replace("portfast bpduguard", "portfast bpduguard\n  portfast bpduguard"),
        EDGE.replace("portfast\n  portfast bpduguard", "no portfast"),
        EDGE.replace("HundredGigE0/0/0/2", "Serial0/0/0/0"),
        EDGE.replace(
            " interface HundredGigE0/0/0/2\n", " interface HundredGigE0/0/0/2\n  portfast edge\n"
        ),
        GUARDS.replace("guard root", "guard bridge"),
    ],
)
def test_invalid_or_unsupported_shapes_are_rejected(native: str):
    with pytest.raises(ConfigError):
        project(native)


def test_profile_and_model_restrictions_are_enforced():
    with pytest.raises(ConfigError):
        Projection("iosxe")
    data = project(EDGE)
    with pytest.raises(ConfigError):
        render("ios", data)
    invalid = {**data, "profile": "ios"}
    with pytest.raises(ConfigError):
        validate(invalid)
    invalid = project(EDGE)
    invalid["xr-mstp-instance"][0]["xr-mstp-port"][0]["bpduguard"] = False
    with pytest.raises(ConfigError):
        validate(invalid)


REGION = """spanning-tree mst EAST
 name CAMPUS
 revision 65535
 instance 0
  priority 28672
 instance 1
  priority 4096
  vlan-id 1-10, 14,20-22,4094
 instance 2
  vlan-ids 101
 interface Bundle-Ether11
 interface HundredGigE0/0/0/2
  portfast bpduguard
"""


def test_explicit_region_and_implicit_participation():
    from opennv_rosetta import ROOT, parse, translate

    parsed = parse("iosxr", REGION)
    cfg = parsed[ROOT]["xr-mstp"]["xr-mstp-instance"][0]
    assert cfg["revision"] == 65535 and cfg["region-name"] == "CAMPUS"
    assert cfg["xr-mstp-port"][0] == {"interface-name": "Bundle-Ether11"}
    assert cfg["mst-tree"][1]["vlan-range"] == [
        {"first": 1, "last": 10},
        {"first": 14},
        {"first": 20, "last": 22},
        {"first": 4094},
    ]
    result = translate("iosxr", parsed)
    assert "vlan-ids 101" in result and "vlan-id 1-10,14,20-22,4094" in result
    assert parse("iosxr", result) == parsed


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("EAST", "a" * 26),
        ("CAMPUS", "a" * 33),
        ("65535", "65536"),
        ("28672", "4095"),
        ("28672", "61441"),
        ("instance 2", "instance 1"),
        ("instance 2", "instance 4095"),
        ("101", "14"),
        ("101", "10-12"),
        ("101", "0"),
        ("101", "4095"),
        ("101", "101-100"),
        ("101", "101-101"),
        ("101", "1,2,3,4,5"),
        ("101", "1,,2"),
        ("101", "10" * 999),
        ("101", "2\n  vlan-id 202"),
        ("101", "202\n instance 3"),
        ("Bundle-Ether11", "Bundle-Ether0"),
    ],
)
def test_invalid_region_fields(key, value):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxr", REGION.replace(key, value))
