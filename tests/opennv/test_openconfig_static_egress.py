"""Keep the selected egress with its gateway across Ethernet port renames."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic.rip.startup.run import inputs
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig

EXAMPLE = Path(__file__).resolve().parents[2] / "examples/iosxe-static-port.cfg"
PORTS = {"GigabitEthernet0/0": "Ethernet0", "GigabitEthernet0/1": "Ethernet4"}
PREFIX = "198.51.100.128/25"


def plan():
    db = inputs(split_unified=True, routing_control=True)["plain"]["db"]
    del db["DEVICE_METADATA"]  # Routing-file ownership belongs to the switch.
    return db


def to_oc(db):
    return to_openconfig(parse("sonic", json.dumps(db)), platform="sonic")


def paths(doc):
    instance = next(t for t in doc[INSTANCES]["network-instance"] if "protocols" in t)
    proto = instance["protocols"]["protocol"][0]
    return proto["static-routes"]["static"][0]["next-hops"]["next-hop"]


@pytest.mark.parametrize("source", ["ios", "iosxe"])
@pytest.mark.parametrize("target", ["ios", "iosxe"])
def test_cisco_port_route_to_the_sonic_restart_control_and_back(source, target):
    original = EXAMPLE.read_text()
    doc = to_openconfig(parse(source, original), platform=source)
    (hop,) = paths(doc)
    assert hop["config"]["recurse"] is False
    assert hop["interface-ref"] == {
        "config": {"interface": "GigabitEthernet0/1", "subinterface": 0}
    }
    sonic = from_openconfig(doc, platform="sonic", interface_map=PORTS)
    assert json.loads(translate("sonic", sonic)) == plan()
    renamed = from_openconfig(
        to_oc(plan()), platform=target, interface_map={v: k for k, v in PORTS.items()}
    )
    assert translate(target, renamed) == original


def test_cli_moves_route_and_port_in_a_single_conversion(tmp_path, monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        main()
        return capsys.readouterr().out

    path = tmp_path / "route.json"
    path.write_text(run("parse", "iosxe", EXAMPLE, "--openconfig"))
    options = [
        part for src, dst in PORTS.items() for part in ("--rename-interface", f"{src}={dst}")
    ]
    rendered = run("translate", "sonic", path, "--openconfig", *options)
    assert rendered == EXAMPLE.with_name("sonic-static-port.json").read_text()
    assert json.loads(rendered) == plan()


@pytest.mark.parametrize("port", ["Ethernet4", "Ethernet4.217"])
@pytest.mark.parametrize("vrf", ["", "VrfRED"])
def test_sonic_ipv6_routes_follow_the_routed_unit(port, vrf):
    prefix = (vrf + "|" if vrf else "") + "2001:db8:43::/64"
    table = "VLAN_SUB_INTERFACE" if "." in port else "INTERFACE"
    db = {
        table: {port: {"vrf_name": vrf} if vrf else {}, port + "|2001:db8:42::1/64": {}},
        "STATIC_ROUTE": {prefix: {"nexthop": "2001:db8:42::2", "ifname": port}},
    }
    if vrf:
        db["VRF"] = {vrf: {}}
    doc = to_oc(db)
    assert paths(doc)[0]["interface-ref"]["config"]["subinterface"] == (217 if "." in port else 0)
    assert json.loads(translate("sonic", from_openconfig(doc, platform="sonic"))) == db
    result = from_openconfig(doc, platform="sonic", interface_map={"Ethernet4": "Ethernet8"})
    assert json.loads(translate("sonic", result)) == json.loads(
        json.dumps(db).replace("Ethernet4", "Ethernet8")
    )
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform="iosxe")
    if vrf:
        del db[table][port]["vrf_name"]
        with pytest.raises(ConfigError):
            to_oc(db)


def test_ecmp_next_hops_retain_their_interfaces_when_order_is_reversed():
    db = plan()
    db["STATIC_ROUTE"][PREFIX] = {
        "nexthop": "203.0.113.2,192.0.2.1",
        "ifname": "Ethernet4,Ethernet0",
    }
    doc = to_oc(db)
    paths(doc).reverse()
    candidate = from_openconfig(
        doc, platform="iosxe", interface_map={dst: src for src, dst in PORTS.items()}
    )
    lines = translate("iosxe", candidate).splitlines()
    assert "ip route 198.51.100.128 255.255.255.128 GigabitEthernet0/0 192.0.2.1" in lines
    assert "ip route 198.51.100.128 255.255.255.128 GigabitEthernet0/1 203.0.113.2" in lines


@pytest.mark.parametrize(
    "gateway", ["203.0.113.1", "203.0.113.0", "203.0.113.255", "192.0.2.1", "0.0.0.0"]
)
def test_gateway_must_be_an_on_link_neighbor(gateway):
    db = plan()
    db["STATIC_ROUTE"][PREFIX]["nexthop"] = gateway
    with pytest.raises(ConfigError):
        to_oc(db)


@pytest.mark.parametrize("target", [None, "nxos", "eos", "iosxe_sdwan", "iosxr", "vyos"])
def test_unmapped_targets_do_not_fall_back_to_unconstrained_lookup(target):
    with pytest.raises(ConfigError):
        from_openconfig(to_oc(plan()), platform=target)


@pytest.mark.parametrize(
    "fault",
    [
        "missing-parent",
        "missing-unit",
        "wrong-port",
        "wrong-unit",
        "recursive",
        "implicit",
        "missing-ref",
        "extra-option",
    ],
)
def test_inconsistent_port_reference_fails_without_modifying_input(fault):
    doc = to_oc(plan())
    hop = paths(doc)[0]
    ref = hop["interface-ref"]["config"]
    if fault == "missing-parent":
        del ref["interface"]
    elif fault == "missing-unit":
        del ref["subinterface"]
    elif fault == "wrong-port":
        ref["interface"] = "Ethernet0"
    elif fault == "wrong-unit":
        ref["subinterface"] = 217
    elif fault == "recursive":
        hop["config"]["recurse"] = True
    elif fault == "implicit":
        del hop["config"]["recurse"]
    elif fault == "missing-ref":
        del hop["interface-ref"]
    elif fault == "extra-option":
        hop["config"]["metric"] = 1
    original = deepcopy(doc)
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform="sonic")
    assert doc == original
