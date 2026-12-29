"""Nexus 7000 RSVP-TE projection subset checks."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.nx_te import Projection, render


def project(native):
    projection = Projection("nxos")
    for statement in inspect("nxos", native).statements:
        projection.consume(statement)
    return projection.data()


def test_documented_n7k_example_round_trips_all_te_prerequisite_commands():
    native = """feature ospf
feature mpls traffic-engineering
router ospf 100
 mpls traffic-eng area 0
 mpls traffic-eng router-id loopback0
interface ethernet 2/1
 mpls traffic-eng tunnels
 mpls traffic-eng bandwidth 1000
interface tunnel-te 100
 ip unnumbered loopback0
 destination 192.0.2.2
 bandwidth 250
 path-option 10 dynamic
 no shutdown
"""
    model = project(native)
    assert model == {
        "profile": "nxos",
        "mpls-te-enabled": True,
        "ospf-te": [{"process": "100", "area": 0, "router-id": "Loopback0"}],
        "te-interface": [{"interface": "Ethernet2/1", "bandwidth": 1000}],
        "te-dynamic-tunnel": [
            {
                "id": 100,
                "unnumbered": "Loopback0",
                "destination": "192.0.2.2",
                "bandwidth": 250,
                "path-option": [{"preference": 10}],
                "enabled": True,
            }
        ],
    }
    assert project(render("nxos", model)) == model


def test_dynamic_backup_path_and_autoroute_variant_round_trip():
    native = """feature mpls traffic-engineering
interface tunnel-te 101
 ip unnumbered loopback7
 destination 198.51.100.7
 bandwidth 5000
 path-option 10 dynamic
 path-option 20 dynamic
 autoroute announce
 no shutdown
"""
    model = project(native)
    assert model["te-dynamic-tunnel"][0]["path-option"] == [{"preference": 10}, {"preference": 20}]
    assert model["te-dynamic-tunnel"][0]["autoroute-announce"] is True
    assert project(render("nxos", model)) == model


def test_shutdown_and_omitted_optional_bandwidth_round_trip():
    native = """feature mpls traffic-engineering
interface tunnel-te 0
 ip unnumbered loopback1
 destination 203.0.113.1
 path-option 1000 dynamic
 shutdown
"""
    model = project(native)
    assert "bandwidth" not in model["te-dynamic-tunnel"][0]
    assert project(render("nxos", model)) == model


def test_no_statements_returns_none():
    assert project("") is None
    assert project("hostname switch1\n") is None
    assert project("router ospf 100\n router-id 192.0.2.1\n") is None


@pytest.mark.parametrize(
    "native",
    [
        "interface tunnel-te 100\n ip unnumbered ethernet 2/1\n destination 192.0.2.2\n path-option 1 dynamic\n no shutdown\n",
        "interface tunnel-te 100\n ip unnumbered loopback0\n destination 192.0.2.2\n path-option 1001 dynamic\n no shutdown\n",
        "interface tunnel-te 100\n ip unnumbered loopback0\n destination 192.0.2.2\n path-option 1 explicit name PATH\n no shutdown\n",
        "interface tunnel-te 100\n ip unnumbered loopback0\n destination 192.0.2.2\n path-option 1 dynamic\n path-option 1 dynamic\n no shutdown\n",
    ],
)
def test_unsupported_or_invalid_forms_reject(native):
    with pytest.raises(ConfigError):
        project("feature mpls traffic-engineering\n" + native)


def test_missing_required_tunnel_leaves_reject():
    with pytest.raises(ConfigError):
        project(
            "feature mpls traffic-engineering\ninterface tunnel-te 100\n ip unnumbered loopback0\n destination 192.0.2.2\n path-option 1 dynamic\n"
        )


def test_duplicate_tunnel_ids_reject():
    native = """feature mpls traffic-engineering
interface tunnel-te 100
 ip unnumbered loopback0
 destination 192.0.2.2
 path-option 1 dynamic
 no shutdown
interface tunnel-te 100
 ip unnumbered loopback0
 destination 192.0.2.3
 path-option 1 dynamic
 no shutdown
"""
    with pytest.raises(ConfigError):
        project(native)
