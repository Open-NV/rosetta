"""Closed-world reference checks for SONiC static route path columns."""

import json

from opennv_rosetta import check_device, parse
from opennv_rosetta.references import check_references

PREFIX = "198.51.100.0/24"


def native_candidate(routes, *, ports=(), vrfs=(), extra=None):
    """Parse a small native fragment, adding only the definitions under test."""
    data = {"STATIC_ROUTE": routes}
    if ports:
        data["PORT"] = {name: {"admin_status": "up"} for name in ports}
    if vrfs:
        data["VRF"] = {name: {"vni": str(10000 + index)} for index, name in enumerate(vrfs)}
    if extra:
        data.update(extra)
    return parse("sonic", json.dumps(data))


def issue_pairs(issues):
    return {(issue.code, issue.item) for issue in issues}


def test_bare_ecmp_checks_each_interface_and_lookup_vrf_and_resolves_with_definitions():
    route = {
        PREFIX: {
            "nexthop": "192.0.2.11,192.0.2.12",
            "ifname": "Ethernet8,Ethernet16",
            "nexthop-vrf": "VrfRED,VrfBLUE",
        }
    }
    missing = check_references(native_candidate(route))
    assert issue_pairs(missing) == {
        ("static-route-interface", 1),
        ("static-route-interface", 2),
        ("static-route-next-hop-vrf", 1),
        ("static-route-next-hop-vrf", 2),
    }

    resolved = native_candidate(
        route,
        ports=("Ethernet8", "Ethernet16"),
        vrfs=("VrfRED", "VrfBLUE"),
    )
    assert check_references(resolved) == ()
    assert (
        check_device(
            "sonic",
            json.dumps(
                {
                    "STATIC_ROUTE": route,
                    "PORT": {
                        "Ethernet8": {"admin_status": "up"},
                        "Ethernet16": {"admin_status": "up"},
                    },
                    "VRF": {"VrfRED": {"vni": "10001"}, "VrfBLUE": {"vni": "10002"}},
                }
            ),
        ).candidate.unresolved
        == ()
    )


def test_vrf_route_checks_destination_and_each_ecmp_leg_independently():
    route = {
        f"VrfDEST|{PREFIX}": {
            "nexthop": "192.0.2.21,192.0.2.22",
            "ifname": "Ethernet24,Ethernet28",
            "nexthop-vrf": "VrfLOOKUP1,VrfLOOKUP2",
        }
    }
    assert issue_pairs(check_references(native_candidate(route))) == {
        ("static-route-vrf", 1),
        ("static-route-vrf", 2),
        ("vrf-static-route-interface", 1),
        ("vrf-static-route-interface", 2),
        ("vrf-static-route-next-hop-vrf", 1),
        ("vrf-static-route-next-hop-vrf", 2),
    }
    assert (
        check_references(
            native_candidate(
                route,
                ports=("Ethernet24", "Ethernet28"),
                vrfs=("VrfDEST", "VrfLOOKUP1", "VrfLOOKUP2"),
            )
        )
        == ()
    )


def test_partial_ecmp_resolution_reports_only_the_missing_leg():
    route = {
        PREFIX: {
            "nexthop": "192.0.2.31,192.0.2.32",
            "ifname": "Ethernet32,Ethernet36",
            "nexthop-vrf": "VrfKNOWN,VrfMISSING",
        }
    }
    issues = check_references(native_candidate(route, ports=("Ethernet32",), vrfs=("VrfKNOWN",)))
    assert issue_pairs(issues) == {
        ("static-route-interface", 2),
        ("static-route-next-hop-vrf", 2),
    }


def test_interface_vrf_conflict_is_reported_only_when_both_tables_are_explicit():
    route = {
        PREFIX: {
            "nexthop": "192.0.2.41",
            "ifname": "Vlan100",
            "nexthop-vrf": "VrfLOOKUP",
        }
    }
    native = {
        "VLAN": {"Vlan100": {"vlanid": "100"}},
        "VLAN_INTERFACE": {"Vlan100": {"vrf_name": "VrfOTHER"}},
        "VRF": {"VrfOTHER": {"vni": "10001"}, "VrfLOOKUP": {"vni": "10002"}},
    }
    assert issue_pairs(check_references(native_candidate(route, extra=native))) == {
        ("static-route-interface-vrf", 1),
    }

    native["VLAN_INTERFACE"]["Vlan100"]["vrf_name"] = "VrfLOOKUP"
    assert check_references(native_candidate(route, extra=native)) == ()


def test_explicit_default_requires_explicit_closed_world_definition():
    default_route = {
        f"default|{PREFIX}": {
            "nexthop": "192.0.2.51",
            "nexthop-vrf": "default",
        }
    }
    candidate = native_candidate(default_route)
    assert issue_pairs(check_references(candidate)) == {
        ("static-route-vrf", 1),
        ("vrf-static-route-next-hop-vrf", 1),
    }
    assert check_references(candidate, implicit_vrfs=("default",)) == ()


def test_enabled_sonic_management_vrf_is_a_known_lookup_vrf():
    route = {PREFIX: {"nexthop": "192.0.2.61", "nexthop-vrf": "mgmt"}}
    enabled = {"MGMT_VRF_CONFIG": {"vrf_global": {"mgmtVrfEnabled": "true"}}}
    assert check_references(native_candidate(route, extra=enabled)) == ()

    disabled = {"MGMT_VRF_CONFIG": {"vrf_global": {"mgmtVrfEnabled": "false"}}}
    assert issue_pairs(check_references(native_candidate(route, extra=disabled))) == {
        ("static-route-next-hop-vrf", 1),
    }


def test_reference_reports_do_not_echo_route_values_or_object_names():
    secret_prefix = "203.0.113.77/32"
    secret_hop = "192.0.2.77"
    secret_port = "Ethernet77"
    secret_vrf = "VrfPRIVATE"
    text = json.dumps(
        {
            "STATIC_ROUTE": {
                secret_prefix: {
                    "nexthop": secret_hop,
                    "ifname": secret_port,
                    "nexthop-vrf": secret_vrf,
                }
            }
        }
    )
    candidate = parse("sonic", text)
    reports = (repr(check_references(candidate)), repr(check_device("sonic", text).candidate))
    for supplied in (secret_prefix, secret_hop, secret_port, secret_vrf):
        assert all(supplied not in report for report in reports)
