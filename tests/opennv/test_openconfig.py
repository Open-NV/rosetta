"""Lossless boundary tests for the supported OpenConfig subset."""

from copy import deepcopy

import pytest

from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

SYSTEM = "openconfig-system:system"
INTERFACES = "openconfig-interfaces:interfaces"
IPV4 = "openconfig-if-ip:ipv4"
IPV6 = "openconfig-if-ip:ipv6"


def candidate(*interfaces, system=None):
    device = {}
    if system is not None:
        device["system"] = {"config": system}
    if interfaces:
        device["interfaces"] = {"interface": list(interfaces)}
    return {ROOT: device}


def interface(name, **config):
    return {"name": name, "config": {"name": name, **config}}


def openconfig_interface(name, *, enabled=True, addresses=(), description=None):
    cfg = {"name": name, "type": "iana-if-type:ethernetCsmacd", "enabled": enabled}
    if description is not None:
        cfg["description"] = description
    row = {"name": name, "config": cfg}
    if addresses:
        unit = {"index": 0, "config": {"index": 0}}
        for value in addresses:
            address, prefix = value.split("/")
            family = IPV4 if "." in address else IPV6
            entry = {
                "ip": address,
                "config": {"ip": address, "prefix-length": int(prefix)},
            }
            unit.setdefault(family, {"addresses": {"address": []}})["addresses"]["address"].append(
                entry
            )
        row["subinterfaces"] = {"subinterface": [unit]}
    return row


def test_round_trip_ipv4_ipv6_enabled_false_and_interface_types():
    source = candidate(
        interface(
            "Ethernet12/3",
            description="uplink",
            enabled=False,
            address=["192.0.2.9/27", "2001:db8::9/64"],
        ),
        interface("Loopback17", address=["198.51.100.7/32"]),
        system={"hostname": "edge-1", "domain-name": "example.net"},
    )

    result = to_openconfig(source)

    assert result[SYSTEM] == {"config": {"hostname": "edge-1", "domain-name": "example.net"}}
    ethernet, loopback = result[INTERFACES]["interface"]
    assert ethernet["config"]["type"] == "iana-if-type:ethernetCsmacd"
    assert ethernet["config"]["enabled"] is False
    assert ethernet["config"]["description"] == "uplink"
    unit = ethernet["subinterfaces"]["subinterface"][0]
    assert unit[IPV4]["addresses"]["address"][0]["config"] == {
        "ip": "192.0.2.9",
        "prefix-length": 27,
    }
    assert unit[IPV6]["addresses"]["address"][0]["ip"] == "2001:db8::9"
    assert loopback["config"]["type"] == "iana-if-type:softwareLoopback"
    assert from_openconfig(result) == source


def test_from_openconfig_accepts_both_families_in_one_subinterface():
    data = {
        INTERFACES: {
            "interface": [
                openconfig_interface("Ethernet1", addresses=("192.0.2.4/24", "2001:db8::4/64"))
            ]
        }
    }
    converted = from_openconfig(data)
    assert converted[ROOT]["interfaces"]["interface"][0]["config"]["address"] == [
        "192.0.2.4/24",
        "2001:db8::4/64",
    ]
    assert to_openconfig(converted) == data


def test_nonzero_subinterface_index_without_tag_is_rejected():
    data = {INTERFACES: {"interface": [openconfig_interface("Ethernet1")]}}
    data[INTERFACES]["interface"][0]["subinterfaces"] = {
        "subinterface": [{"index": 17, "config": {"index": 17}}]
    }
    with pytest.raises(ConfigError):
        from_openconfig(data)


def test_conflicting_interface_names_are_rejected():
    data = {INTERFACES: {"interface": [openconfig_interface("Ethernet1")]}}
    data[INTERFACES]["interface"][0]["config"]["name"] = "Ethernet2"
    with pytest.raises(ConfigError):
        from_openconfig(data)

    with pytest.raises(ConfigError):
        to_openconfig(candidate({"name": "Ethernet1", "config": {"name": "Ethernet2"}}))


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        [],
        {"openconfig-system:system": {"config": {}}},
        {"openconfig-system:system": {"config": {"hostname": 17}}},
        {INTERFACES: {"interface": [{"name": "Ethernet1"}]}},
        {INTERFACES: {"interface": [openconfig_interface("Ethernet1", addresses=("bad/24",))]}},
        {
            INTERFACES: {
                "interface": [openconfig_interface("Ethernet1", addresses=("192.0.2.1/99",))]
            }
        },
    ],
)
def test_malformed_or_empty_openconfig_raises_config_error(data):
    with pytest.raises(ConfigError):
        from_openconfig(data)


def test_multiple_ipv4_addresses_are_rejected_without_primary_semantics():
    source = candidate(interface("Ethernet1", address=["192.0.2.1/24", "192.0.2.2/24"]))
    with pytest.raises(ConfigError, match="Multiple IPv4"):
        to_openconfig(source)

    data = {INTERFACES: {"interface": [openconfig_interface("Ethernet1")]}}
    unit = {"index": 0, "config": {"index": 0}}
    unit[IPV4] = {
        "addresses": {
            "address": [
                {"ip": ip, "config": {"ip": ip, "prefix-length": 24}}
                for ip in ("192.0.2.1", "192.0.2.2")
            ]
        }
    }
    data[INTERFACES]["interface"][0]["subinterfaces"] = {"subinterface": [unit]}
    with pytest.raises(ConfigError):
        from_openconfig(data)


def test_valid_but_unmodeled_openconfig_fields_are_rejected():
    data = {INTERFACES: {"interface": [openconfig_interface("Ethernet1")]}}
    data[INTERFACES]["interface"][0]["config"]["mtu"] = 9000
    with pytest.raises(ConfigError):
        from_openconfig(data)


def test_unsupported_native_sections_are_rejected():
    source = candidate(interface("Ethernet1"))
    source[ROOT]["interfaces"]["interface"][0]["config"]["mtu"] = 9000
    with pytest.raises(ConfigError):
        to_openconfig(source)

    source = candidate(interface("Ethernet1"))
    source[ROOT]["routing"] = {"static": {}}
    with pytest.raises(ConfigError):
        to_openconfig(source)


def test_from_openconfig_does_not_mutate_input():
    data = {INTERFACES: {"interface": [openconfig_interface("Ethernet1")]}}
    original = deepcopy(data)
    from_openconfig(data)
    assert data == original
