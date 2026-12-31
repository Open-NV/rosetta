"""Cross-platform OpenConfig static route conversion."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
CASES = {
    row["platform"]: row
    for row in json.loads((BASE / "fixtures/openconfig-static.json").read_text())
}
EXPECTED = [
    ("0.0.0.0/0", "192.0.2.1"),
    ("0.0.0.0/0", "192.0.2.2"),
    ("203.0.113.0/24", "192.0.2.3"),
    ("::/0", "2001:db8::1"),
    ("::/0", "2001:db8::2"),
    ("2001:db8:1::/64", "2001:db8::3"),
]


def _static_routes(data, network_instance="default"):
    instances = data["openconfig-network-instance:network-instances"]["network-instance"]
    instance = next(row for row in instances if row["name"] == network_instance)
    protocols = instance["protocols"]["protocol"]
    static = next(
        row for row in protocols if row["config"]["identifier"] == "openconfig-policy-types:STATIC"
    )
    return static["static-routes"]["static"]


def _route_pairs(data):
    pairs = []
    for route in _static_routes(data):
        prefix = route["config"]["prefix"]
        for hop in route["next-hops"]["next-hop"]:
            pairs.append((prefix, hop["config"]["next-hop"]))
    return sorted(pairs)


@pytest.mark.parametrize("source", PLATFORMS)
@pytest.mark.parametrize("target", PLATFORMS)
def test_static_routes_survive_cross_platform_matrix(source, target):
    source_native = parse(source, CASES[source]["native"])
    data = to_openconfig(source_native, platform=source)
    assert _route_pairs(data) == sorted(EXPECTED)

    candidate = from_openconfig(data, platform=target)
    rendered = translate(target, candidate)
    restored = parse(target, rendered)
    intended = parse(target, CASES[target]["native"])
    assert restored[ROOT]["routing"]["static-route"] == intended[ROOT]["routing"]["static-route"]
    assert to_openconfig(restored, platform=target) == data


VRF_PLATFORMS = tuple(p for p in PLATFORMS if p != "iosxe_sdwan")


def _bindings(platform):
    return {"vrf_tables": {"VrfRED": 101}} if platform == "vyos" else {}


@pytest.mark.parametrize("source", VRF_PLATFORMS)
@pytest.mark.parametrize("target", VRF_PLATFORMS)
def test_default_and_named_routes_may_overlap_without_sharing_paths(source, target):
    candidate = parse(source, CASES[source]["vrf_native"])
    data = to_openconfig(candidate, platform=source, **_bindings(source))
    want = {
        "default": {
            "203.0.113.0/24": {"192.0.2.102", "198.51.100.2"},
            "2001:db8:99::/64": {"2001:db8:1::2", "2001:db8:2::2"},
        },
        "VrfRED": {"203.0.113.0/24": {"198.51.100.10"}, "2001:db8:99::/64": {"2001:db8:3::2"}},
    }
    for name, prefixes in want.items():
        assert {
            r["prefix"]: {nh["config"]["next-hop"] for nh in r["next-hops"]["next-hop"]}
            for r in _static_routes(data, name)
        } == prefixes
    rendered = translate(target, from_openconfig(data, platform=target, **_bindings(target)))
    assert rendered == CASES[target]["vrf_native"]
    assert to_openconfig(parse(target, rendered), platform=target, **_bindings(target)) == data


@pytest.mark.parametrize("platform", ["iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos"])
def test_numeric_service_vpn_routes(platform):
    raw = "vrf definition 101\n!\nip route vrf 101 203.0.113.0 255.255.255.0 198.51.100.10\nipv6 route vrf 101 2001:db8:99::/64 2001:db8:3::2\n"
    source = parse("iosxe_sdwan", raw)
    data = to_openconfig(source, platform="iosxe_sdwan")
    kw = {"vrf_tables": {"101": 201}} if platform == "vyos" else {}
    cmds = translate(platform, from_openconfig(data, platform=platform, **kw))
    back = to_openconfig(parse(platform, cmds), platform=platform, **kw)
    assert back == data
    assert translate("iosxe_sdwan", from_openconfig(back, platform="iosxe_sdwan")) == raw
