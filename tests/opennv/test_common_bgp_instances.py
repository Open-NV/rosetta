"""OpenConfig BGP conversion across NX-OS network instances."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig

BASE = Path(__file__).parents[2]
NATIVE = next(
    row["native"]
    for row in json.loads((BASE / "fixtures/research/nxos.json").read_text())
    if row["id"] == "nxos-bgp-vrf-overlapping-peers"
).removeprefix("feature bgp\n")


def instances(data):
    return {row["name"]: row for row in data[INSTANCES]["network-instance"]}


def bgp_protocol(instance):
    (protocol,) = [
        row
        for row in instance.get("protocols", {}).get("protocol", [])
        if row["config"]["identifier"] == "openconfig-policy-types:BGP"
    ]
    return protocol["bgp"]


def test_nxos_bgp_peer_and_router_id_remain_scoped_to_each_network_instance():
    model = parse("nxos", NATIVE)
    data = to_openconfig(model, platform="nxos")
    tables = instances(data)
    assert set(tables) == {"default", "RED", "BLUE"}

    expected = {
        "default": ("192.0.2.1", "64513"),
        "RED": ("192.0.2.101", "64514"),
        "BLUE": ("192.0.2.102", "64515"),
    }
    for name, (router_id, peer_as) in expected.items():
        bgp = bgp_protocol(tables[name])
        assert bgp["global"]["config"] == {"as": 64512, "router-id": router_id}
        (peer,) = bgp["neighbors"]["neighbor"]
        assert peer["neighbor-address"] == "192.0.2.2"
        assert peer["config"]["peer-as"] == int(peer_as)
        (family,) = peer["afi-safis"]["afi-safi"]
        assert family["afi-safi-name"] == "openconfig-bgp-types:IPV4_UNICAST"
        assert family["config"]["enabled"] is True

    imported = from_openconfig(data, platform="nxos")
    assert imported == model
    rendered = translate("nxos", imported)
    assert parse("nxos", rendered) == model
    assert rendered.count("neighbor 192.0.2.2") == 3
    assert to_openconfig(parse("nxos", rendered), platform="nxos") == data


def test_vrf_only_bgp_does_not_create_a_default_instance():
    native = NATIVE.replace(
        " router-id 192.0.2.1\n neighbor 192.0.2.2\n  remote-as 64513\n"
        "  address-family ipv4 unicast\n",
        "",
    )
    data = to_openconfig(parse("nxos", native), platform="nxos")
    assert set(instances(data)) == {"RED", "BLUE"}
    assert from_openconfig(data, platform="nxos") == parse("nxos", native)


def test_mismatched_local_as_across_network_instances_is_rejected():
    data = to_openconfig(parse("nxos", NATIVE), platform="nxos")
    blue = instances(data)["BLUE"]
    bgp_protocol(blue)["global"]["config"]["as"] = 64513
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="nxos")


def test_nxos_bgp_vrf_model_refuses_another_native_target():
    model = parse("nxos", NATIVE)
    assert model[ROOT]["routing"]["bgp"]["vpn-instance"]
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_openconfig_conversion_refuses_to_drop_vrf_send_community():
    native = NATIVE.replace(
        "   address-family ipv4 unicast\n",
        "   address-family ipv4 unicast\n    send-community\n",
        1,
    )
    with pytest.raises(ConfigError):
        to_openconfig(parse("nxos", native), platform="nxos")


def test_reordered_instances_keep_every_peer_and_refuse_unsupported_targets():
    data = to_openconfig(parse("nxos", NATIVE), platform="nxos")
    tables = instances(data)
    data[INSTANCES]["network-instance"] = [tables[k] for k in ("BLUE", "default", "RED")]
    imported = from_openconfig(data, platform="nxos")
    assert instances(to_openconfig(imported, platform="nxos")) == tables
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="iosxe")


def test_named_static_routes_and_bgp_can_share_instances_without_replacing_one_another():
    native = NATIVE
    paths = {"RED": "192.0.2.30", "BLUE": "192.0.2.40"}
    for name, gateway in paths.items():
        native = native.replace(
            f"vrf context {name}\n",
            f"vrf context {name}\n ip route 203.0.113.0/24 {gateway}\n",
        )
    model = parse("nxos", native)
    data = to_openconfig(model, platform="nxos")
    tables = instances(data)
    for name, gateway in paths.items():
        protocols = tables[name]["protocols"]["protocol"]
        assert {item["name"] for item in protocols} == {"STATIC", "BGP"}
        routes = next(p["static-routes"] for p in protocols if p["name"] == "STATIC")
        (route,) = routes["static"]
        (hop,) = route["next-hops"]["next-hop"]
        assert (route["prefix"], hop["config"]["next-hop"]) == ("203.0.113.0/24", gateway)
    assert from_openconfig(data, platform="nxos") == model
