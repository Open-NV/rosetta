"""IOS and autonomous IOS XE static routes with an Ethernet exit interface."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "tail,expected_tail",
    [("", {}), (" 25", {"distance": 25}), (" 25 track 101", {"distance": 25, "track": 101})],
)
def test_ethernet_exit_route_round_trips_with_optional_distance_and_track(
    profile, tail, expected_tail
):
    native = (
        "interface GigabitEthernet0/0\n"
        " ip address 192.0.2.1 255.255.255.0\n"
        "!\n"
        f"ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/0 192.0.2.2{tail}\n"
    )

    candidate = parse(profile, native)
    (route,) = candidate[ROOT]["routing"]["static-route"]
    assert route == {
        "prefix": "203.0.113.0/24",
        "next-hop": "192.0.2.2",
        "profile": profile,
        "exit-interface": "GigabitEthernet0/0",
        **expected_tail,
    }
    expected_refs = ["static-route-track"] if "track" in expected_tail else []
    assert [issue.code for issue in check_references(candidate)] == expected_refs
    with pytest.raises(ConfigError):
        translate("iosxe" if profile == "ios" else "ios", candidate)
    rendered = translate(profile, candidate)
    assert f"GigabitEthernet0/0 192.0.2.2{tail}" in rendered
    assert parse(profile, rendered) == candidate


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_missing_exit_interface_is_reported(profile):
    native = "ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/9 192.0.2.2\n"
    candidate = parse(profile, native)
    assert [issue.code for issue in check_references(candidate)] == ["static-route-exit-interface"]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "interfaces",
    [
        "interface GigabitEthernet0/0\n vrf forwarding BLUE\n ip address 192.0.2.1 255.255.255.0\n!\n",
        "interface GigabitEthernet0/0\n switchport\n switchport mode access\n!\n",
    ],
)
def test_ethernet_exit_route_rejects_vrf_and_layer2_interfaces(profile, interfaces):
    native = interfaces + "ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/0 192.0.2.2\n"
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_duplicate_prefix_and_next_hop_route_is_rejected(profile):
    native = (
        "interface GigabitEthernet0/0\n ip address 192.0.2.1 255.255.255.0\n!\n"
        "ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/0 192.0.2.2\n"
        "ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/0 192.0.2.2 25\n"
    )
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "route",
    [
        "ip route 203.0.113.0 255.255.255.0 Loopback0 192.0.2.2\n",
        "ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/0 224.0.0.1\n",
        "ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/0 0.0.0.0\n",
    ],
)
def test_non_ethernet_and_non_unicast_exit_route_forms_are_rejected(profile, route):
    native = (
        "interface GigabitEthernet0/0\n ip address 192.0.2.1 255.255.255.0\n!\n"
        "interface Loopback0\n ip address 198.51.100.1 255.255.255.255\n!\n" + route
    )
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_managed_iosxe_does_not_accept_autonomous_ethernet_route_form():
    native = (
        "interface GigabitEthernet0/0\n ip address 192.0.2.1 255.255.255.0\n!\n"
        "ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/0 192.0.2.2\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_two_ethernet_next_hops_keep_separate_bfd_bindings_and_readback_drift(profile):
    native = """interface GigabitEthernet0/0
 ip address 192.0.2.1 255.255.255.0
 bfd interval 300 min_rx 300 multiplier 3
!
interface GigabitEthernet0/1
 ip address 198.51.100.1 255.255.255.0
 bfd interval 300 min_rx 300 multiplier 3
!
ip route static bfd GigabitEthernet 0/0 192.0.2.2
ip route static bfd GigabitEthernet 0/1 198.51.100.2
ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/0 192.0.2.2
ip route 203.0.113.0 255.255.255.0 GigabitEthernet 0/1 198.51.100.2
"""
    candidate = parse(profile, native)
    routes = candidate[ROOT]["routing"]["static-route"]
    assert {(row["prefix"], row["next-hop"], row["exit-interface"]) for row in routes} == {
        ("203.0.113.0/24", "192.0.2.2", "GigabitEthernet0/0"),
        ("203.0.113.0/24", "198.51.100.2", "GigabitEthernet0/1"),
    }
    bfd = candidate[ROOT]["routing"]["bfd"]["setting"]
    assert {row["interface"]: row["static-neighbor"] for row in bfd} == {
        "GigabitEthernet0/0": ["192.0.2.2"],
        "GigabitEthernet0/1": ["198.51.100.2"],
    }

    rendered = translate(profile, candidate)
    assert parse(profile, rendered) == candidate
    second = "ip route 203.0.113.0 255.255.255.0 GigabitEthernet0/1 198.51.100.2\n"
    assert rendered.count(second) == 1
    lost_second_path = rendered.replace(second, "")
    check = check_device(profile, rendered, readback=lost_second_path)
    assert check.comparison == "different"
    assert "static-route-ethernet-next-hop-review-required" in check.candidate.issues
    warning = "bfd-static-peer-without-explicit-exit-route-review-required"
    assert warning not in check.candidate.issues
    assert warning in check.readback.issues
    reassigned = rendered.replace(second, second.replace("Ethernet0/1", "Ethernet0/0"))
    drift = check_device(profile, rendered, readback=reassigned)
    assert drift.comparison == "different"
    assert warning in drift.readback.issues
