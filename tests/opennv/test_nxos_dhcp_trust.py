"""Focused NX-OS DHCP snooping trust-boundary parser regressions."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


def test_nxos_dhcp_snooping_trusted_l2_uplink_roundtrip():
    native = """feature dhcp
vlan 120
!
ip dhcp snooping
ip dhcp snooping vlan 120
interface Ethernet1/48
 switchport
 switchport mode trunk
 ip dhcp snooping trust
!
interface Ethernet1/10
 switchport
 switchport mode access
 switchport access vlan 120
!
"""

    candidate = parse("nxos", native)
    protection = candidate[ROOT]["l2-protection"]
    assert protection["config"] == {"dhcp-snooping": True}
    assert protection["dhcp-vlan"] == [120]
    assert protection["interface"] == [{"name": "Ethernet1/48", "config": {"dhcp-trust": True}}]

    rendered = translate("nxos", candidate)
    assert "feature dhcp" in rendered
    assert "ip dhcp snooping vlan 120" in rendered
    assert " ip dhcp snooping trust" in rendered
    assert parse("nxos", rendered) == candidate


def test_nxos_dhcp_snooping_trust_rejects_missing_feature_or_l2_switchport():
    prefix = "ip dhcp snooping\nip dhcp snooping vlan 120\n"
    trusted_port = (
        "interface Ethernet1/48\n switchport\n switchport mode trunk\n ip dhcp snooping trust\n!\n"
    )
    with pytest.raises(ConfigError):
        parse("nxos", prefix + trusted_port)

    routed_port = (
        "interface Ethernet1/48\n"
        " no switchport\n"
        " ip address 192.0.2.1/24\n"
        " ip dhcp snooping trust\n"
        "!\n"
    )
    with pytest.raises(ConfigError):
        parse("nxos", "feature dhcp\n" + prefix + routed_port)


def test_nxos_dhcp_snooping_trusted_port_channel_roundtrip():
    native = """feature dhcp
feature lacp
ip dhcp snooping
ip dhcp snooping vlan 120
interface port-channel 12
 switchport
 switchport mode trunk
 ip dhcp snooping trust
!
interface Ethernet1/1
 switchport
 channel-group 12 mode active
!
"""

    candidate = parse("nxos", native)
    protection = candidate[ROOT]["l2-protection"]
    assert protection["interface"] == [{"name": "port-channel12", "config": {"dhcp-trust": True}}]
    assert parse("nxos", translate("nxos", candidate)) == candidate


def test_nxos_dhcp_snooping_trust_rejects_aggregated_member_and_range():
    prefix = "feature dhcp\nfeature lacp\nip dhcp snooping\nip dhcp snooping vlan 120\n"
    member = """interface Ethernet1/1
 switchport
 channel-group 12 mode active
 ip dhcp snooping trust
!
"""
    with pytest.raises(ConfigError):
        parse("nxos", prefix + member)

    port_range = """interface range Ethernet1/1-2
 switchport
 ip dhcp snooping trust
!
"""
    with pytest.raises(ConfigError):
        parse("nxos", prefix + port_range)

    invalid_port_channel = """interface port-channel 4097
 switchport
 switchport mode trunk
 ip dhcp snooping trust
!
"""
    with pytest.raises(ConfigError):
        parse("nxos", prefix + invalid_port_channel)


@pytest.mark.parametrize("port", ["port-channel 1", "Port-channel12", "port-channel4096"])
def test_aggregate_trust_requires_independent_member_and_server_checks(port):
    native = f"""feature dhcp
vlan 120
!
ip dhcp snooping
ip dhcp snooping vlan 120
interface {port}
 switchport
 switchport mode access
 switchport access vlan 120
 ip dhcp snooping trust
!
"""
    candidate = parse("nxos", native)
    result = check_device("nxos", native, readback=translate("nxos", candidate))
    assert "l2-protection-bundle-members-and-server-path-review-required" in result.candidate.issues
    assert result.candidate.round_trip and not result.passed_offline_checks
    assert parse("nxos", translate("nxos", candidate)) == candidate


@pytest.mark.parametrize(
    "command",
    [
        "ip arp inspection trust",
        "ip verify source dhcp-snooping-vlan",
        "ip dhcp snooping trust\n ip arp inspection trust",
    ],
)
def test_aggregate_dhcp_trust_does_not_expand_other_protections(command):
    native = f"""feature dhcp
vlan 120
!
ip dhcp snooping
ip dhcp snooping vlan 120
ip arp inspection vlan 120
interface port-channel 12
 switchport
 switchport mode access
 switchport access vlan 120
 {command}
!
"""
    with pytest.raises(ConfigError):
        parse("nxos", native)
