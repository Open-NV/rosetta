"""Peer options use native placement and keep control values independent of routes."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures/typed"
PEER = "192.0.2.2"
IOS = f"router bgp 64512\n neighbor {PEER} remote-as 64513\n neighbor {PEER} "


@pytest.mark.parametrize("source", PLATFORMS)
@pytest.mark.parametrize("target", PLATFORMS)
def test_peer_session_options_across_targets(source, target):
    rows = json.loads((FIXTURES / f"{source}.json").read_text())
    for case in rows:
        if not case["id"].startswith(("multihop-", "peertimers-")):
            continue
        intended = case["expected"]
        data = parse(source, case["native"])
        assert data == intended
        assert parse(target, translate(target, data)) == intended


@pytest.mark.parametrize(
    "setting",
    [
        "timers 10 1",
        "timers 10 2",
        "timers 65536 120",
        "timers 30 65536",
        "timers -1 90",
        "timers 0 0",
        "timers 10",
        "timers 30 90 10",
        "ebgp-multihop 256",
        "ebgp-multihop 0",
        "ebgp-multihop",
        "description one\n neighbor 192.0.2.2 description two",
        "description LAB; show running-config",
        "description " + ("x" * 81),
    ],
)
def test_invalid_or_unmodeled_neighbor_options(setting):
    with pytest.raises(ConfigError):
        parse("iosxe", IOS + setting)


def test_ebgp_scope_cannot_become_internal_via_merge():
    cfg = parse("ios", IOS + "ebgp-multihop 3")
    update = parse("ios", "router bgp 64512\n neighbor 192.0.2.2 remote-as 64512")
    with pytest.raises(ConfigError):
        merge(update, cfg)


def test_isolated_vyos_timer_cannot_imply_a_cli_default():
    native = """set protocols bgp system-as 64512
set protocols bgp neighbor 192.0.2.2 timers keepalive 15
set protocols bgp neighbor 192.0.2.2 remote-as 64513
"""
    cfg = parse("vyos", native)
    for name in ("sonic", "vyos"):
        assert parse(name, translate(name, cfg)) == cfg
    for name in ("ios", "iosxe", "iosxe_sdwan", "eos", "iosxr", "nxos"):
        with pytest.raises(ConfigError):
            translate(name, cfg)


def test_global_and_service_vpn_peer_reuse_with_distinct_timers():
    config = (
        IOS
        + """timers 10 30
 address-family ipv4 unicast vrf 33
  neighbor 192.0.2.2 description SERVICE TRANSIT
  neighbor 192.0.2.2 timers 30 90
  neighbor 192.0.2.2 remote-as 64533
  neighbor 192.0.2.2 ebgp-multihop 2
 exit-address-family"""
    )
    candidate = parse("iosxe_sdwan", config)
    bgp = candidate[ROOT]["routing"]["bgp"]
    assert bgp["neighbor"][0]["config"]["hold-time"] == 30
    assert bgp["vrf-afi-safi"][0]["neighbor"][0]["config"]["hold-time"] == 90
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", candidate)) == candidate


@pytest.mark.parametrize(
    "invalid",
    [
        {"ebgp_multihop_ttl": "5"},
        {"ebgp_multihop": "true"},
        {"ebgp_multihop": "false", "ebgp_multihop_ttl": "5"},
        {"keepalive": 22},
        {"name": ""},
    ],
)
def test_sonic_incomplete_session_config_cannot_change_ttl_or_types(invalid):
    native = {
        "BGP_GLOBALS": {"default": {"local_asn": "64512"}},
        "BGP_NEIGHBOR": {"default|192.0.2.2": {"asn": "64513", **invalid}},
    }
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))
