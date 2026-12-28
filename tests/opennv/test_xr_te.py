"""Typed IOS XR RSVP-TE and OSPF fast-reroute checks."""

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.device_check import check_device


def test_research_examples_round_trip():
    cases = [
        "rsvp\n interface TenGigE0/0/0/7\n  bandwidth 10000 mbps 2000 mbps sub-pool 1000 mbps\n",
        "rsvp\n interface HundredGigE0/0/0/0\n  bandwidth 100000 mbps 10000 mbps sub-pool 5000 mbps\n",
        "mpls traffic-eng\n interface TenGigE0/0/0/7\n",
        "interface Loopback0\n ipv4 address 192.0.2.201 255.255.255.255\ninterface tunnel-te 201\n ipv4 unnumbered Loopback0\n destination 192.0.2.21\n path-option 1 dynamic\n",
        "interface Loopback0\n ipv4 address 192.0.2.202 255.255.255.255\ninterface tunnel-te 202\n ipv4 unnumbered Loopback0\n destination 192.0.2.22\n path-option 1 dynamic\n path-option 20 dynamic\n",
        "mpls traffic-eng\n named-tunnels\n  tunnel-te L-TO-PE\n   destination 192.0.2.23\n   path-option PRIMARY\n    preference 10\n    computation dynamic\n",
        "mpls traffic-eng\n named-tunnels\n  tunnel-te L-TO-PE2\n   destination 192.0.2.24\n   path-option PRIMARY\n    preference 10\n    computation dynamic\n   path-option BACKUP\n    preference 20\n    computation dynamic\n",
        "router ospf EDGE\n area 7\n  interface TenGigE0/0/0/8\n   fast-reroute per-link enable\n",
        "router ospf CORE\n area 0\n  interface HundredGigE0/0/0/1\n   fast-reroute per-link enable\n",
        "router ospf CORE\n area 9\n  interface TenGigE0/0/0/9\n   fast-reroute per-link enable\n  interface TenGigE0/0/0/10\n   fast-reroute per-link enable\n",
    ]
    for native in cases:
        device = parse("iosxr", native)
        output = translate("iosxr", device)
        assert parse("iosxr", output) == device


@pytest.mark.parametrize(
    "native",
    [
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 100 mbps 200 mbps sub-pool 50 mbps\n",
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 100 mbps 10 mbps sub-pool 20 mbps\n  bandwidth 100 mbps 10 mbps sub-pool 20 mbps\n",
        "interface tunnel-te 1\n ipv4 unnumbered Loopback0\n destination 192.0.2.1\n path-option 0 dynamic\n",
        "interface tunnel-te 1\n destination 192.0.2.1\n path-option 1 dynamic\n",
        "mpls traffic-eng\n named-tunnels\n  tunnel-te N\n   destination 192.0.2.1\n   path-option P\n    preference 1\n    computation explicit P\n",
        "router ospf O\n area 0\n  interface TenGigE0/0/0/1\n   fast-reroute per-prefix enable\n",
    ],
)
def test_invalid_or_unsupported_forms_reject(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_duplicate_tunnel_rejects():
    with pytest.raises(ConfigError):
        parse(
            "iosxr",
            "interface tunnel-te 10\n destination 192.0.2.1\n path-option 1 dynamic\ninterface tunnel-te 10\n destination 192.0.2.2\n path-option 1 dynamic\n",
        )


@pytest.mark.parametrize(
    "native",
    [
        "rsvp\n",
        "mpls traffic-eng\n",
        "mpls traffic-eng\n named-tunnels\n",
        "mpls traffic-eng\n named-tunnels\n  tunnel-te N\n   destination 192.0.2.1\n   path-option P\n    preference 10\n",
        "mpls traffic-eng\n named-tunnels\n  tunnel-te N\n   destination 192.0.2.1\n   destination 192.0.2.2\n   path-option P\n    preference 10\n    computation dynamic\n",
        "mpls traffic-eng\n named-tunnels\n  tunnel-te N\n   destination 192.0.2.1\n   path-option P\n    preference 10\n    preference 20\n    computation dynamic\n",
        "mpls traffic-eng\n named-tunnels\n  tunnel-te N\n   destination 192.0.2.1\n   path-option P\n    preference 10\n    computation dynamic\n   path-option P\n    preference 20\n    computation dynamic\n",
        "interface Loopback0\n ipv4 address 192.0.2.1 255.255.255.255\ninterface tunnel-te 7\n ipv4 unnumbered Loopback0\n destination 192.0.2.7\n path-option 1 dynamic\n  unexpected child\n",
    ],
)
def test_adversarial_scope_and_repeated_named_leaves_reject(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_numbered_tunnel_requires_typed_ipv4_unnumbered_source():
    check = check_device(
        "iosxr",
        "interface tunnel-te 8\n ipv4 unnumbered Loopback0\n destination 192.0.2.8\n path-option 1 dynamic\n",
    )
    assert not check.passed_offline_checks
    assert [issue.code for issue in check.candidate.unresolved] == ["xr-te-unnumbered-source"]


def test_named_path_options_keep_their_own_name_and_preference():
    native = (
        "mpls traffic-eng\n named-tunnels\n  tunnel-te N\n"
        "   destination 192.0.2.9\n   path-option FIRST\n    preference 10\n"
        "    computation dynamic\n   path-option SECOND\n    preference 20\n"
        "    computation dynamic\n"
    )
    device = parse("iosxr", native)
    tunnel = device["opennv-rosetta:device"]["xr-te"]["rsvp-tunnel"][0]
    assert tunnel["path-option"] == [
        {"name": "FIRST", "preference": 10},
        {"name": "SECOND", "preference": 20},
    ]
    assert parse("iosxr", translate("iosxr", device)) == device


def test_igp_coexistence_preserves_process_and_interface_ownership():
    from opennv_rosetta import ROOT, check_device

    cli = """router ospf LAB-IGP
 mpls traffic-eng router-id 192.0.2.1
 area 0
  interface Loopback0
 !
 area 7
  interface TenGigE0/0/0/2
   fast-reroute per-link enable
   cost 30
  !
  interface TenGigE0/0/0/3
   cost 40
 !
!
router isis CORE
 net 49.0001.1920.0000.0007.00
 address-family ipv4 unicast
  segment-routing mpls
 !
 address-family ipv6 unicast
 !
!
"""
    model = parse("iosxr", cli)
    assert model[ROOT]["xr-te"]["lfa"] == [
        {"process": "LAB-IGP", "area": 7, "interface": "TenGigE0/0/0/2"}
    ]
    result = translate("iosxr", model)
    assert result.count("fast-reroute per-link enable") == 1
    assert result.count("mpls traffic-eng router-id") == 1
    assert result.count("segment-routing mpls") == 1
    assert parse("iosxr", result) == model
    assert (
        "xr-te-reservation-topology-and-repair-review-required"
        in check_device("iosxr", cli).candidate.issues
    )
