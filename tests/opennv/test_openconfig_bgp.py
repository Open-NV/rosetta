"""Check explicit BGP settings, routing table boundaries and loss prevention."""

from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, _check_schema, from_openconfig, to_openconfig

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
SOURCE = (EXAMPLES / "iosxe-bgp-peer.cfg").read_text()
DUAL = """router bgp 4200000000
 neighbor 192.0.2.2 remote-as 4200000001
 neighbor 192.0.2.2 ebgp-multihop 5
 neighbor 2001:db8::2 remote-as 4200000000
 neighbor 2001:db8::2 timers 10 30
 address-family ipv4
  neighbor 192.0.2.2 activate
 exit-address-family
 address-family ipv6
  neighbor 192.0.2.2 activate
  neighbor 2001:db8::2 activate
 exit-address-family
!
"""


def export(source=SOURCE):
    return to_openconfig(parse("iosxe", source), platform="iosxe")


def protocol(data):
    return data[INSTANCES]["network-instance"][0]["protocols"]["protocol"][0]


def neighbor(data):
    return protocol(data)["bgp"]["neighbors"]["neighbor"][0]


@pytest.mark.parametrize(
    "target", ["ios", "iosxe", "iosxe_sdwan", "eos", "nxos", "iosxr", "sonic", "vyos"]
)
@pytest.mark.parametrize("source", [SOURCE, DUAL])
def test_activation_round_trip(target, source):
    data = export(source)
    original = deepcopy(data)
    native = translate(target, from_openconfig(data, platform=target))
    actual = to_openconfig(parse(target, native), platform=target)
    assert actual == original == data
    if source == DUAL:
        assert "router-id" not in protocol(actual)["bgp"]["global"]["config"]
        peer = neighbor(actual)
        assert peer["ebgp-multihop"]["config"] == {"enabled": True, "multihop-ttl": 5}
        assert [af["config"]["afi-safi-name"] for af in peer["afi-safis"]["afi-safi"]] == [
            "openconfig-bgp-types:IPV4_UNICAST",
            "openconfig-bgp-types:IPV6_UNICAST",
        ]
    else:
        assert neighbor(actual)["timers"]["config"] == {
            "keepalive-interval": "20.0",
            "hold-time": "60.0",
        }
        assert neighbor(actual)["config"]["description"] == "EXTRANET-PEER"


def test_global_peering_with_other_routing_tables_and_unordered_protocols():
    raw = (EXAMPLES / "eos-static.cfg").read_text() + translate(
        "eos", from_openconfig(export(), platform="eos")
    )
    model = parse("eos", raw)
    data = to_openconfig(model, platform="eos")
    tables = {row["name"]: row for row in data[INSTANCES]["network-instance"]}
    default = tables["default"]["protocols"]["protocol"]
    assert {row["name"] for row in default} == {"STATIC", "BGP"}
    assert [row["name"] for row in tables["VrfRED"]["protocols"]["protocol"]] == ["STATIC"]
    default.reverse()
    assert from_openconfig(data, platform="eos") == model
    tables["VrfRED"]["protocols"]["protocol"].append(default.pop())
    _check_schema(data)
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="eos")


def test_activation_needs_known_target_and_matching_source():
    data = export()
    with pytest.raises(ConfigError):
        from_openconfig(data)
    xr = from_openconfig(data, platform="iosxr")
    with pytest.raises(ConfigError):
        to_openconfig(xr, platform="nxos")
    with pytest.raises(ConfigError):
        to_openconfig(parse("iosxe", SOURCE), platform="sonic")


@pytest.mark.parametrize("option", ["network", "policy", "source"])
def test_unsupported_native_options_do_not_disappear(option):
    native = parse("iosxe", SOURCE)
    bgp = native[ROOT]["routing"]["bgp"]
    if option == "network":
        bgp["afi-safi"][0]["network"] = ["198.51.100.0/24"]
    elif option == "policy":
        bgp["afi-safi"][0]["peer"][0]["config"]["route-map-in"] = "FILTER"
    else:
        bgp["neighbor"][0]["config"]["update-source"] = {
            "profile": "iosxe",
            "interface": "Loopback1",
        }
    translate("iosxe", native)
    with pytest.raises(ConfigError):
        to_openconfig(native, platform="iosxe")


@pytest.mark.parametrize(
    "change", ["disabled", "unspecified", "shutdown", "partial", "fraction", "policy", "name"]
)
def test_unrepresentable_openconfig_is_rejected(change):
    data = export()
    row = neighbor(data)
    activation = row["afi-safis"]["afi-safi"][0]["config"]
    if change == "disabled":
        activation["enabled"] = False
    elif change == "unspecified":
        del activation["enabled"]
    elif change == "shutdown":
        row["config"]["enabled"] = False
    elif change == "partial":
        del row["timers"]["config"]["hold-time"]
    elif change == "fraction":
        row["timers"]["config"]["hold-time"] = "60.5"
    elif change == "policy":
        row["config"]["send-community"] = "BOTH"
    else:
        p = protocol(data)
        p["name"] = p["config"]["name"] = "OTHER"
    _check_schema(data)
    with pytest.raises(ConfigError):
        translate("eos", from_openconfig(data, platform="eos"))


def test_schema_rejects_bgp_attached_to_static():
    data = export()
    p = protocol(data)
    p["identifier"] = p["config"]["identifier"] = "openconfig-policy-types:STATIC"
    with pytest.raises(ConfigError):
        _check_schema(data)
