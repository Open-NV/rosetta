"""A Nexus ingress port ACL must never become a routed attachment."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig

CASES = {
    row["id"]: row["native"]
    for row in json.loads((Path(__file__).parents[2] / "fixtures/research/nxos.json").read_text())
    if row["id"].startswith("nxos-pacl-")
}
NATIVE = CASES["nxos-pacl-ipv4-ethernet"]


@pytest.mark.parametrize("case", CASES)
def test_keep_layer2_binding_across_replay(case):
    text = CASES[case]
    value = parse("nxos", text)
    config = value[ROOT]["interfaces"]["interface"][0]["config"]
    (binding,) = config["access-group"]
    assert binding["scope"] == "port" and binding["direction"] == "in"
    command = "ip port access-group" if binding["family"] == "ipv4" else "ipv6 port traffic-filter"
    real = translate("nxos", value)
    assert real.index(" switchport\n") < real.index(command)
    assert parse("nxos", real) == value
    check = check_device("nxos", text, readback=real)
    assert "nxos-port-acl-layer2-and-hardware-review-required" in check.candidate.issues
    assert not check.passed_offline_checks
    for target in ("ios", "eos", "iosxr"):
        with pytest.raises(ConfigError):
            translate(target, value)
    with pytest.raises(ConfigError):
        to_openconfig(value, platform="nxos")


@pytest.mark.parametrize(
    "replacement",
    [
        "no switchport",
        "ip address 192.0.2.1/24",
        "ipv6 address 2001:db8::1/64",
        "ipv6 port traffic-filter OTHER in",
        "channel-group 1 mode active",
    ],
)
def test_no_layer3_or_member_port_or_second_port_acl(replacement):
    with pytest.raises(ConfigError):
        parse("nxos", NATIVE.replace(" switchport\n", " " + replacement + "\n"))


@pytest.mark.parametrize(
    "name", ["Vlan12", "mgmt0", "Ethernet1/1.20", "Loopback10", "port-channel0"]
)
def test_port_acls_are_not_management_routed_or_subinterface_filters(name):
    with pytest.raises(ConfigError):
        parse("nxos", NATIVE.replace("Ethernet1/11", name))


def test_guard_scope_during_validation_conversion_and_merge():
    port_only = NATIVE.replace(" switchport\n", "")
    value = parse("nxos", port_only)
    routed = parse("nxos", port_only.replace("ip port access-group", "ip access-group"))
    to_openconfig(routed, platform="nxos")
    with pytest.raises(ConfigError):
        to_openconfig(value, platform="nxos")
    assert merge(value, value) == value
    for before, after in ((value, routed), (routed, value)):
        with pytest.raises(ConfigError):
            merge(before, after)
    binding = value[ROOT]["interfaces"]["interface"][0]["config"]["access-group"][0]
    binding["direction"] = "out"
    with pytest.raises(ConfigError):
        validate(value)
    binding.update(platform="eos", direction="in")
    with pytest.raises(ConfigError):
        validate(value)
    with pytest.raises(ConfigError):
        parse("nxos", port_only.replace("PACL4 in", "PACL4 out"))
