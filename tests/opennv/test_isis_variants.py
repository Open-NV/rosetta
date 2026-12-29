from __future__ import annotations

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


def round_trip(profile: str, source: str):
    candidate = parse(profile, source)
    rendered = translate(profile, candidate)
    assert parse(profile, rendered) == candidate
    return candidate, rendered


def test_eos_dual_stack_multi_topology_and_ipv6_interface_metric_round_trip():
    source = """router isis CORE
 net 49.0001.0000.0000.0003.00
 address-family ipv4 unicast
 address-family ipv6 unicast
  multi-topology
interface Ethernet5
 isis enable CORE
 isis metric 30
 isis multi-topology address-family ipv4 unicast
interface Ethernet6
 isis enable CORE
 isis ipv6 metric 70
 isis multi-topology address-family ipv6 unicast
"""
    model, rendered = round_trip("eos", source)
    process = model["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process["eos-multi-topology"] == ["ipv6-unicast"]
    assert process["interface"] == [
        {
            "name": "Ethernet5",
            "enabled": True,
            "metric": 30,
            "multi-topology-family": ["ipv4-unicast"],
        },
        {
            "name": "Ethernet6",
            "enabled": True,
            "ipv6-metric": 70,
            "multi-topology-family": ["ipv6-unicast"],
        },
    ]
    assert "  multi-topology\n" in rendered
    assert " isis multi-topology address-family ipv4 unicast\n" in rendered
    assert " isis ipv6 metric 70\n" in rendered


def test_eos_multi_topology_round_trips_when_interfaces_precede_process():
    source = """interface Ethernet5
 isis enable CORE
 isis multi-topology address-family ipv4 unicast
interface Ethernet6
 isis enable CORE
 isis ipv6 metric 70
 isis multi-topology address-family ipv6 unicast
router isis CORE
 net 49.0001.0000.0000.0003.00
 address-family ipv4 unicast
 address-family ipv6 unicast
  multi-topology
"""
    model, rendered = round_trip("eos", source)
    process = model["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process["eos-multi-topology"] == ["ipv6-unicast"]
    assert [row["name"] for row in process["interface"]] == ["Ethernet5", "Ethernet6"]
    assert "isis multi-topology address-family ipv4 unicast" in rendered


def test_flattened_ceos_multi_topology_campaign_round_trips_complete_config():
    source = """ip routing
ipv6 unicast-routing
router isis EOS-ISIS-LAB
 net 49.0001.0000.0000.0101.00
 is-type level-2
 address-family ipv4 unicast
 address-family ipv6 unicast
  multi-topology
interface Ethernet1
 no switchport
 ip address 192.0.2.101/30
 ipv6 address 2001:db8:71::1/64
 isis enable EOS-ISIS-LAB
 isis metric 30
 isis ipv6 metric 70
 isis multi-topology address-family ipv4 unicast
interface Ethernet2
 no switchport
 ip address 192.0.2.105/30
 ipv6 address 2001:db8:72::1/64
 isis enable EOS-ISIS-LAB
 isis metric 31
 isis ipv6 metric 71
 isis multi-topology address-family ipv6 unicast
interface Ethernet3
 no switchport
 ip address 192.0.2.109/30
 ipv6 address 2001:db8:73::1/64
 isis enable EOS-ISIS-LAB
 isis metric 32
 isis ipv6 metric 72
"""
    model, rendered = round_trip("eos", source)
    process = model["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process["eos-multi-topology"] == ["ipv6-unicast"]
    assert [row["name"] for row in process["interface"]] == [
        "Ethernet1",
        "Ethernet2",
        "Ethernet3",
    ]
    assert [row["ipv6-metric"] for row in process["interface"]] == [70, 71, 72]
    assert "ipv6 unicast-routing" in rendered


def test_eos_router_passive_ethernet_round_trips_without_inferred_activation():
    source = """router isis CORE
 net 49.0001.0000.0000.0004.00
 address-family ipv4 unicast
 passive ethernet 7
"""
    model, rendered = round_trip("eos", source)
    device = model["opennv-rosetta:device"]
    assert device["interfaces"]["interface"] == [
        {"name": "Ethernet7", "config": {"name": "Ethernet7", "eos-isis-passive": True}}
    ]
    assert "isis passive" in rendered
    assert "isis enable CORE" not in rendered


def test_nxos_path_limit_and_interface_metric_round_trip_in_complete_process():
    source = """feature isis
router isis FABRIC
 net 49.0001.0000.0000.0002.00
 is-type level-2
 address-family ipv4 unicast
 maximum-paths 4
interface Ethernet1/2
 ip router isis FABRIC
 isis metric 120 level-2
"""
    model, rendered = round_trip("nxos", source)
    process = model["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process["nxos-maximum-paths"] == 4
    assert process["interface"][0]["metric-level-2"] == 120
    assert "maximum-paths 4" in rendered
    assert "isis metric 120 level-2" in rendered


@pytest.mark.parametrize(
    ("profile", "source"),
    [
        (
            "eos",
            "interface Ethernet4\n isis multi-topology address-family ipv6 unicast\n",
        ),
        ("eos", "interface Ethernet4\n isis ipv6 metric 70\n"),
        (
            "nxos",
            "feature isis\nrouter isis LAB\n"
            " net 49.0001.0000.0000.0001.00\n"
            " address-family ipv4 unicast\n"
            "interface Ethernet1/1\n isis metric 20 level-2\n",
        ),
    ],
)
def test_interface_settings_do_not_infer_missing_isis_activation(profile, source):
    with pytest.raises(ConfigError):
        parse(profile, source)


@pytest.mark.parametrize(
    "interface_command",
    ["isis ipv6 metric 70", "isis multi-topology address-family ipv6 unicast"],
)
def test_eos_multi_topology_interface_settings_need_global_multi_topology(interface_command):
    source = f"""router isis CORE
 net 49.0001.0000.0000.0003.00
 address-family ipv4 unicast
 address-family ipv6 unicast
interface Ethernet5
 isis enable CORE
 {interface_command}
"""
    with pytest.raises(ConfigError):
        parse("eos", source)


def test_nxos_bare_overload_bit_remains_rejected_by_documented_command_shape():
    source = """feature isis
router isis LAB
 net 49.0001.0000.0000.0001.00
 address-family ipv4 unicast
 set-overload-bit
"""
    with pytest.raises(ConfigError):
        parse("nxos", source)


def test_eos_passive_uses_documented_router_syntax():
    with pytest.raises(ConfigError):
        parse(
            "eos",
            "router isis CORE\n"
            " net 49.0001.0000.0000.0004.00\n"
            " address-family ipv4 unicast\n"
            " passive-interface ethernet 7\n",
        )


@pytest.mark.parametrize(
    "command,port",
    [
        ("passive loopback 0", "Loopback0"),
        ("passive vlan 301", "Vlan301"),
        ("passive port-channel 12", "Port-Channel12"),
    ],
)
def test_router_scoped_passive_logical_interface(command, port):
    from opennv_rosetta.references import check_references

    source = (
        "router isis CORE\n net 49.0001.0000.0000.0003.00\n is-type level-1-2\n"
        " address-family ipv4 unicast\n " + command + "\n"
    )
    model = parse("eos", source)
    assert {r.code for r in check_references(model)} == {"eos-isis-passive-logical-interface"}
    assert command in translate("eos", model)
    assert parse("eos", translate("eos", model)) == model
    full = parse("eos", source + "interface " + port + "\n description LAB\n")
    assert not check_references(full)
    assert parse("eos", translate("eos", full)) == full


@pytest.mark.parametrize(
    "command",
    [
        "passive-interface Loopback0",
        "passive vlan 4095",
        "passive vlan 0",
        "passive port-channel 0",
    ],
)
def test_eos_isis_rejects_ios_only_spelling_and_bad_logical_ids(command):
    native = (
        "router isis CORE\n net 49.0001.0000.0000.0003.00\n is-type level-1-2\n"
        " address-family ipv4 unicast\n " + command + "\n"
        "interface Ethernet1\n isis enable CORE\n isis metric 25\n"
    )
    with pytest.raises(ConfigError):
        parse("eos", native)
