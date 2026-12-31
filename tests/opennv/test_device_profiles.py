"""Exercise interacting subsystems and keyed edits without a running device."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, inspect, merge, parse, translate
from opennv_rosetta.render import normalized

DEVICES = Path(__file__).resolve().parents[2] / "fixtures/devices"


@pytest.fixture(params=PLATFORMS)
def profile(request):
    platform = request.param
    suffix = {"sonic": "json", "vyos": "set"}.get(platform, "cfg")
    return platform, (DEVICES / f"{platform}.{suffix}").read_text()


def transit(device):
    return next(
        x["config"]
        for x in device[ROOT]["interfaces"]["interface"]
        if "198.51.100.0/31" in x["config"].get("address", ())
    )


def test_composite_device_semantics(profile):
    platform, source = profile
    assert inspect(platform, source).native() == source
    model = parse(platform, source)
    device = model[ROOT]
    system = device["system"]["config"]
    assert system["hostname"] == "LAB-" + platform.upper().replace("_", "-")
    assert system["snmp-location"] == "Lab Hall 7"
    assert system["snmp-contact"] == "Network Operations"
    assert system["name-server"] == ["192.0.2.53"]
    assert system["ntp-server"] == ["192.0.2.123"]
    uplink = transit(model)
    if platform == "iosxr":
        # This fixture sets the Ethernet frame size with no explicit IP MTU.
        assert uplink["xr-frame-mtu"] == 1500
        assert not {"mtu", "xr-ipv4-mtu", "xr-ipv6-mtu"} & uplink.keys()
    else:
        assert uplink["mtu"] == 1500
    assert uplink["description"] == "TRANSIT A"
    assert uplink["address"] == ["198.51.100.0/31", "2001:db8:1::1/64"]
    routing = device["routing"]
    assert routing["static-route"] == [{"prefix": "203.0.113.0/24", "next-hop": "198.51.100.1"}]
    bgp = routing["bgp"]
    assert bgp["config"] == {"local-as": 64512, "router-id": "192.0.2.101"}
    if platform == "iosxe_sdwan":
        assert "neighbor" not in bgp
        (family,) = bgp["vrf-afi-safi"]
        assert family["vrf"] == "10" and family["redistribute-omp"]
        (peer,) = family["neighbor"]
        assert peer["address"] == "192.0.2.2" and peer["config"]["activate"]
        assert device["sd-wan"]["transport"][0]["name"] == uplink["name"]
        assert device["sd-wan"]["omp"]["ecmp-limit"] == 4
        (relay,) = device["dhcp-relay"]["relay"]
        assert relay["interface-vrf"] == "10"
        assert relay["servers"] == ["192.0.2.53", "192.0.2.54"]
    else:
        (peer,) = bgp["neighbor"]
        assert peer["address"] == "198.51.100.1"
        if platform == "sonic":
            (network,) = device["network-instances"]["network-instance"]
            (mapping,) = device["overlays"]["vxlan"]["vlan-vni"]
            assert mapping["vni"] == network["config"]["vni"] == 50120
            assert mapping["vlan"] == device["vlans"]["member"][0]["vlan-id"] == 120
        else:
            assert routing["ospfv2-process"][0]["router-id"] == "192.0.2.101"
            assert bgp["afi-safi"][0]["network"] == ["203.0.113.0/24"]
    if platform in {"iosxr", "nxos"}:
        (afi,) = peer["neighbor-afi-safi"]
        assert afi["name"] == "ipv4-unicast" and afi["profile"] == platform
        policy = "route-policy-out" if platform == "iosxr" else "route-map-out"
        expected = {"activate": True, policy: "LAB-EXPORT"}
        if platform == "iosxr":
            expected["route-policy-in"] = "LAB-IMPORT"
        assert afi["config"] == expected
    assert peer["config"]["remote-as"] == 64513
    assert peer["config"]["description"] == "LAB PEER"
    assert peer["config"]["keepalive"] == 30
    assert peer["config"]["hold-time"] == 90
    rendered = translate(platform, model)
    replay = parse(platform, rendered)
    assert normalized(replay) == normalized(model)
    assert translate(platform, replay) == rendered


def test_composite_edit_preserves_unrelated_configuration(profile):
    platform, source = profile
    running = parse(platform, source)
    expected = deepcopy(running)
    transit(expected)["description"] = "TRANSIT REVISED"
    name = transit(running)["name"]
    patch = {"name": name, "config": {"name": name, "description": "TRANSIT REVISED"}}
    candidate = merge({ROOT: {"interfaces": {"interface": [patch]}}}, running)
    assert candidate == expected
    assert transit(running)["description"] == "TRANSIT A"
    assert normalized(parse(platform, translate(platform, candidate))) == normalized(expected)


def test_invalid_statement_never_produces_partial_candidate(profile):
    platform, source = profile
    if platform == "sonic":
        raw = json.loads(source)
        raw["PORT"]["Ethernet0"]["unknown_field"] = "REDACTME"
        source = json.dumps(raw)
    elif platform == "vyos":
        source += "set interfaces ethernet eth0 unknown-field REDACTME\n"
    else:
        source = source.replace(
            " description TRANSIT A", " description TRANSIT A\n unknown-field REDACTME"
        )
    assert inspect(platform, source).native() == source
    with pytest.raises(ConfigError) as error:
        parse(platform, source)
    assert "REDACTME" not in str(error.value)


@pytest.mark.parametrize("platform", ["ios", "iosxe", "iosxe_sdwan", "eos"])
@pytest.mark.parametrize(
    "code,level",
    list(
        enumerate(
            (
                "emergencies",
                "alerts",
                "critical",
                "errors",
                "warnings",
                "notifications",
                "informational",
                "debugging",
            )
        )
    ),
)
def test_trap_severity_aliases(platform, code, level):
    model = parse(platform, f"logging trap {code}\n")
    assert model[ROOT]["system"]["config"]["log-trap-level"] == level
    assert translate(platform, model).strip() == "logging trap " + level
    assert parse(platform, "logging trap " + level) == model


@pytest.mark.parametrize("value", ["8", "07", "-1", "info", "warnings extra"])
def test_unsupported_eos_log_severity(value):
    with pytest.raises(ConfigError):
        parse("eos", "logging trap " + value)
