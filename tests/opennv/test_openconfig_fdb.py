"""Preserve MAC/VLAN/port bindings, or reject a lossy OpenConfig conversion."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import (
    INSTANCES,
    INTERFACES,
    _check_schema,
    from_openconfig,
    to_openconfig,
)
from opennv_rosetta.openconfig_switching import ETHERNET, SWITCHED

ACCESS = """vlan 100
!
vlan 101
!
interface Ethernet3
 switchport
 switchport mode access
 switchport access vlan 100
!
interface Ethernet4
 switchport
 switchport mode trunk
 switchport trunk allowed vlan 100,101
!
"""
DEST = "mac address-table static 02ab.00cd.00ef vlan 100 interface Ethernet3\n"
MAC = "02:ab:00:cd:00:ef"
TIMER = "mac address-table aging-time "


def export(text=ACCESS + DEST):
    return to_openconfig(parse("eos", text), platform="eos")


def instance(doc):
    return doc[INSTANCES]["network-instance"][0]


def entries(doc):
    return instance(doc)["fdb"]["mac-table"]["entries"]["entry"]


def test_same_address_in_two_vlans_and_swapped_ports():
    raw = ACCESS + DEST + DEST.replace("100", "101").replace("Ethernet3", "Ethernet4")
    doc = export(raw)
    before = deepcopy(doc)
    assert entries(doc) == [
        {
            "mac-address": MAC,
            "vlan": vlan,
            "config": {"mac-address": MAC, "vlan": vlan},
            "interface": {"interface-ref": {"config": {"interface": port}}},
        }
        for vlan, port in ((100, "Ethernet3"), (101, "Ethernet4"))
    ]
    target = from_openconfig(
        doc, platform="eos", interface_map={"Ethernet3": "Ethernet4", "Ethernet4": "Ethernet3"}
    )
    assert doc == before
    rendered = translate("eos", target)
    assert "02ab.00cd.00ef vlan 100 interface Ethernet4\n" in rendered
    assert "02ab.00cd.00ef vlan 101 interface Ethernet3\n" in rendered
    assert parse("eos", rendered) == target


def test_port_channel_is_the_destination_and_nexus_uses_its_own_syntax():
    raw = (ACCESS + DEST).replace("Ethernet3", "Port-Channel12")
    doc = export(raw)
    names = {"Port-Channel12": "port-channel21", "Ethernet4": "Ethernet1/4"}
    target = from_openconfig(doc, platform="nxos", interface_map=names)
    text = translate("nxos", target)
    assert "02ab.00cd.00ef vlan 100 port-channel 21\n" in text
    assert parse("nxos", text) == target


def test_uppercase_and_lowercase_are_one_mac():
    doc = export()
    row = entries(doc)[0]
    row["config"]["mac-address"] = row["mac-address"] = MAC.upper()
    assert from_openconfig(doc, platform="eos") == parse("eos", ACCESS + DEST)
    entries(doc).append(entries(export())[0])
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform="eos")


@pytest.mark.parametrize("target", [None, "sonic", "iosxr", "vyos", "iosxe_sdwan"])
def test_reject_unmapped_destinations(target):
    with pytest.raises(ConfigError):
        from_openconfig(export(), platform=target)


@pytest.mark.parametrize("source", [None, "nxos", "iosxe", "ios"])
def test_source_profile_is_required(source):
    with pytest.raises(ConfigError):
        to_openconfig(parse("eos", ACCESS + DEST), platform=source)


def test_partial_eos_switchports_need_independent_readback():
    raw = (ACCESS + DEST).replace(" switchport\n", "")
    with pytest.raises(ConfigError, match="Confirm"):
        export(raw)
    with pytest.raises(ConfigError, match="Confirm"):
        export(raw.replace(" switchport mode access\n", ""))


@pytest.mark.parametrize(
    "tail",
    [
        "mac address-table static 02ab.00cd.0001 vlan 100 drop\n",
        "mac address-table static 03ab.00cd.0001 vlan 100 interface Ethernet3 Ethernet4\n",
    ],
)
def test_mixed_actions_never_silently_lose_a_destination(tail):
    candidate = parse("eos", ACCESS + DEST + tail)
    assert len(candidate[ROOT]["static-fdb"]["entry"]) == 2
    with pytest.raises(ConfigError, match="unicast"):
        to_openconfig(candidate, platform="eos")


@pytest.mark.parametrize(
    "problem",
    [
        "missing-vlan",
        "mismatched-vlan-key",
        "mismatched-mac-key",
        "absent-port",
        "moved-port",
        "disallowed-trunk",
        "zero",
        "group",
        "unsupported-option",
        "state",
        "no-reference",
        "unit",
        "bad-address",
        "no-table",
        "no-vlans",
        "l3-instance",
        "duplicate",
        "reused-name",
    ],
)
def test_invalid_imports(problem):
    doc = export()
    ni = instance(doc)
    row = entries(doc)[0]
    ref = row["interface"]["interface-ref"]["config"]
    mapping = {}
    if problem == "missing-vlan":
        row["vlan"] = row["config"]["vlan"] = 120
    elif problem == "mismatched-vlan-key":
        row["vlan"] = 101
    elif problem == "mismatched-mac-key":
        row["config"]["mac-address"] = "02:00:00:00:00:01"
    elif problem == "absent-port":
        ref["interface"] = "Ethernet7"
        mapping = {"Ethernet3": "Ethernet7"}
    elif problem == "moved-port":
        row["vlan"] = row["config"]["vlan"] = 101
    elif problem == "disallowed-trunk":
        ref["interface"] = "Ethernet4"
        doc[INTERFACES]["interface"][1][ETHERNET][SWITCHED]["config"]["trunk-vlans"] = [101]
    elif problem in {"zero", "group", "bad-address"}:
        bad = {
            "zero": "00:00:00:00:00:00",
            "group": "03:00:00:00:00:01",
            "bad-address": "02ab.00cd.00ef",
        }
        row["mac-address"] = row["config"]["mac-address"] = bad[problem]
    elif problem == "unsupported-option":
        ni["fdb"]["config"] = {"maximum-entries": 4096}
    elif problem == "state":
        row["state"] = {"mac-address": MAC, "vlan": 100}
    elif problem == "no-reference":
        del row["interface"]
    elif problem == "unit":
        ref["subinterface"] = 0
    elif problem == "no-table":
        ni["fdb"].clear()
    elif problem == "no-vlans":
        del ni["vlans"]
    elif problem == "l3-instance":
        ni["config"]["type"] = "openconfig-network-instance-types:L3VRF"
        with pytest.raises(ConfigError):
            _check_schema(doc)
    elif problem == "duplicate":
        entries(doc).append(deepcopy(row))
    elif problem == "reused-name":
        mapping = {"Ethernet4": "Ethernet3"}
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform="eos", interface_map=mapping)


PROFILES = ("ios", "iosxe", "nxos", "eos")


@pytest.mark.parametrize("source", PROFILES)
@pytest.mark.parametrize("target", PROFILES)
@pytest.mark.parametrize("seconds", [120, 65535])
def test_dynamic_aging_is_a_global_timer_in_seconds(source, target, seconds):
    raw = f"{TIMER}{seconds}\n"
    doc = to_openconfig(parse(source, raw), platform=source)
    assert instance(doc)["fdb"] == {"config": {"mac-aging-time": seconds}}
    rebound = from_openconfig(doc, platform=target)
    assert translate(target, rebound) == raw
    assert parse(target, raw) == rebound


def test_aging_and_static_destinations_coexist():
    doc = export(ACCESS + DEST + TIMER + "240\n")
    assert instance(doc)["fdb"]["config"] == {"mac-aging-time": 240}
    assert entries(doc)[0]["mac-address"] == MAC
    target = from_openconfig(
        doc, platform="nxos", interface_map={"Ethernet3": "Ethernet1/3", "Ethernet4": "Ethernet1/4"}
    )
    text = translate("nxos", target)
    assert "mac address-table aging-time 240\n" in text
    assert "02ab.00cd.00ef vlan 100 interface ethernet 1/3\n" in text
    assert parse("nxos", text) == target


@pytest.mark.parametrize("value", ["0", "65536", "300 vlan 100", "300 routed-mac"])
def test_disabled_large_or_scoped_timers_remain_native(value):
    candidate = parse("iosxe", TIMER + value + "\n")
    with pytest.raises(ConfigError):
        to_openconfig(candidate, platform="iosxe")


@pytest.mark.parametrize("value", [0, 1, 119, 65536, "300", False, True, None])
def test_enforce_target_range_on_import(value):
    doc = export(TIMER + "120\n")
    instance(doc)["fdb"]["config"]["mac-aging-time"] = value
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform="nxos")


def test_source_profile_and_target_minimum_do_not_change_the_timer():
    native = parse("ios", TIMER + "10\n")
    with pytest.raises(ConfigError):
        to_openconfig(native, platform="iosxe")
    doc = to_openconfig(native, platform="ios")
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform="nxos")
    assert translate("eos", from_openconfig(doc, platform="eos")) == TIMER + "10\n"
