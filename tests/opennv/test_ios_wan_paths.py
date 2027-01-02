"""Preserve IOS WAN route options and the routed unit that resolves each gateway."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig
from opennv_rosetta.references import check_references

DEFAULT = "ip route 0.0.0.0 0.0.0.0 "
GW = "192.0.2.2"
UNIT = "GigabitEthernet0/1.17"


def handoff(profile, vrf):
    declaration = binding = table = ""
    if vrf:
        declaration = ("ip vrf" if profile == "ios" else "vrf definition") + " PARTNER\n!\n"
        binding = (" ip" if profile == "ios" else "") + " vrf forwarding PARTNER\n"
        table = "vrf PARTNER "
    return (
        f"{declaration}interface {UNIT}\n encapsulation dot1q 217\n"
        f"{binding} ip address 192.0.2.1 255.255.255.252\n!\n"
        f"ip route {table}203.0.113.0 255.255.255.0 {UNIT} {GW}\n"
    )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("vrf", [False, True])
def test_port_rename_moves_route_with_tagged_link_and_keeps_routing_table(profile, vrf):
    native = handoff(profile, vrf)
    candidate = parse(profile, native)
    assert not check_references(candidate)
    doc = to_openconfig(candidate, platform=profile)
    (instance,) = [i for i in doc[INSTANCES]["network-instance"] if "protocols" in i]
    assert instance["name"] == ("PARTNER" if vrf else "default")
    (protocol,) = instance["protocols"]["protocol"]
    (route,) = protocol["static-routes"]["static"]
    (path,) = route["next-hops"]["next-hop"]
    assert path["interface-ref"]["config"] == {
        "interface": "GigabitEthernet0/1",
        "subinterface": 17,
    }
    assert path["config"]["recurse"] is False
    rename = {"GigabitEthernet0/1": "GigabitEthernet0/3"}
    target = "iosxe" if profile == "ios" else "ios"
    model = from_openconfig(doc, platform=target, interface_map=rename)
    assert translate(target, model) == handoff(target, vrf).replace("0/1.17", "0/3.17")
    path["interface-ref"]["config"]["subinterface"] = 217
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform=target, interface_map=rename)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("vrf", [False, True])
@pytest.mark.parametrize(
    "port", ["GigabitEthernet0/1.17", "Port-channel21", "Port-channel21.19", "Vlan217"]
)
def test_keep_all_wan_options_on_the_right_next_hop(profile, vrf, port):
    start = DEFAULT.replace("ip route ", "ip route vrf PARTNER ") if vrf else DEFAULT
    first = f"{start}{port} {GW} 5 name PRIMARY track 101 tag 4294967295\n"
    second = f"{start}198.51.100.2 200 name SECONDARY tag 1\n"
    model = parse(profile, first + second)
    rows = model[ROOT]["routing"]["vrf-static-route" if vrf else "static-route"]
    assert len(rows) == 2
    primary = next(r for r in rows if r["next-hop"] == GW)
    assert primary == {
        **({"vrf": "PARTNER"} if vrf else {}),
        "prefix": "0.0.0.0/0",
        "next-hop": GW,
        "profile": profile,
        "distance": 5,
        "exit-interface": port,
        "route-name": "PRIMARY",
        "tag": 4294967295,
        "track": 101,
    }
    rendered = translate(profile, model)
    assert set(rendered.splitlines()) == {first.strip(), second.strip()}
    assert parse(profile, rendered) == model
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform=profile)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_explicit_global_lookup_requires_an_exit_in_the_default_table(profile):
    native = handoff(profile, True).replace(f"{GW}\n", f"{GW} global 20 name VIA-ISP tag 5\n")
    with pytest.raises(ConfigError):
        parse(profile, native)
    native = "".join(
        line for line in native.splitlines(keepends=True) if "vrf forwarding" not in line
    )
    candidate = parse(profile, native)
    assert translate(profile, candidate) == native
    assert not check_references(candidate)
    assert (
        "static-route-ethernet-next-hop-review-required"
        in check_device(profile, native).candidate.issues
    )
    with pytest.raises(ConfigError):
        to_openconfig(candidate, platform=profile)
    absent = native.replace(f"interface {UNIT}\n", "interface GigabitEthernet0/2.17\n")
    assert [r.code for r in check_references(parse(profile, absent))] == [
        "vrf-static-route-exit-interface"
    ]


@pytest.mark.parametrize("option", ["tag 12", "name HQ-WAN"])
def test_reject_loss_of_native_option_even_without_port_or_tracker(option):
    native = f"{DEFAULT}{GW} {option}\n"
    model = parse("ios", native)
    assert translate("ios", model) == native
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="ios")
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "value",
    [
        f"{GW} tag 0",
        f"{GW} tag 4294967296",
        f"{GW} global",
        f"{GW} name bad;name",
        f"{GW} name A name B",
        f"{GW} tag 10 track 5",
        f"{GW} tag -3",
        f"Vlan4095 {GW}",
        f"Vlan0 {GW}",
        f"Port-channel0 {GW}",
        f"Ethernet1.4294967296 {GW}",
        f"GigabitEthernet1.0 {GW}",
        f"GigabitEthernet1.1.2 {GW}",
    ],
)
def test_invalid_ethernet_options_fail_closed(value):
    with pytest.raises(ConfigError):
        parse("iosxe", DEFAULT + value + "\n")
