import pytest

from opennv_rosetta.cisco_nve import (
    Projection,
    interface_lines,
    interface_names,
    render_definitions,
    validate,
    vlan_lines,
)
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(profile, text):
    projection = Projection(profile)
    for statement in inspect(profile, text).statements:
        projection.consume(statement)
    return projection.data()


def test_nxos_nve_vlan_mapping_and_anycast_gateway_round_trip():
    native = (
        "feature nv overlay\n"
        "feature vn-segment-vlan-based\n"
        "fabric forwarding anycast-gateway-mac 0200.0000.00aa\n"
        "vlan 220\n vn-segment 10220\n"
        "interface nve1\n source-interface loopback1\n"
        " host-reachability protocol bgp\n"
        " member vni 10220 ingress-replication protocol bgp\n"
        "interface vlan 220\n fabric forwarding mode anycast-gateway\n"
    )
    data = project("nxos", native)
    assert data == {
        "profile": "nxos",
        "feature": ["nv-overlay", "vn-segment-vlan-based"],
        "anycast-gateway-mac": "0200.0000.00aa",
        "cisco-vlan-vni": [{"vlan": 220, "vni": 10220}],
        "nve-interface": [
            {
                "name": "nve1",
                "source-interface": "Loopback1",
                "host-reachability": "bgp",
                "member-vni": [{"vni": 10220, "replication": "ingress-bgp"}],
            }
        ],
        "cisco-anycast-interface": ["Vlan220"],
    }
    assert "feature nv overlay\n" in render_definitions("nxos", data)
    assert vlan_lines("nxos", 220, data) == ["vn-segment 10220"]
    assert interface_lines("nxos", "nve1", data) == [
        "source-interface Loopback1",
        "host-reachability protocol bgp",
        "member vni 10220",
        " ingress-replication protocol bgp",
    ]
    assert interface_lines("nxos", "Vlan220", data) == ["fabric forwarding mode anycast-gateway"]
    assert interface_names(data) == {"nve1", "Vlan220"}


def test_nxos_multisite_bgw_requires_and_round_trips_complete_site_and_nve():
    native = (
        "feature nv overlay\n"
        "evpn multisite border-gateway 100\n"
        "interface nve1\n"
        " source-interface loopback1\n"
        " host-reachability protocol bgp\n"
        " multisite border-gateway interface loopback10\n"
        " member vni 50120 ingress-replication protocol bgp\n"
    )
    data = project("nxos", native)
    assert data["multisite-site-id"] == "100"
    assert data["nve-interface"][0]["multisite-border-gateway-interface"] == "Loopback10"
    assert render_definitions("nxos", data) == (
        "feature nv overlay\nevpn multisite border-gateway 100\n"
    )
    assert interface_lines("nxos", "nve1", data) == [
        "source-interface Loopback1",
        "host-reachability protocol bgp",
        "multisite border-gateway interface Loopback10",
        "member vni 50120",
        " ingress-replication protocol bgp",
    ]


@pytest.mark.parametrize(
    "native",
    [
        "interface nve1\n multisite border-gateway interface loopback10\n",
        "evpn multisite border-gateway 100\ninterface nve1\n"
        " source-interface loopback1\n host-reachability protocol bgp\n"
        " multisite border-gateway interface loopback1\n"
        " member vni 50120 ingress-replication protocol bgp\n",
        "evpn multisite border-gateway 0\n",
        "evpn multisite border-gateway 281474976710656\n",
        "evpn multisite border-gateway 100\nevpn multisite border-gateway 101\n",
    ],
)
def test_nxos_multisite_bgw_rejects_incomplete_or_invalid_context(native):
    with pytest.raises(ConfigError):
        project("nxos", native)


def test_nxos_multisite_bgw_fragment_stays_incomplete():
    fragment = (
        "interface loopback10\n ip address 192.0.2.10/32\n"
        "interface nve1\n multisite border-gateway interface loopback10\n"
    )
    with pytest.raises(ConfigError):
        project("nxos", fragment)


def test_iosxe_nve_and_all_active_esi_are_profile_specific():
    native = (
        "interface nve 1\n source-interface Loopback0\n"
        " host-reachability protocol bgp\n member vni 10120 ingress-replication\n"
        "interface Port-channel100\n evpn ethernet-segment 1\n"
        "  identifier type 3 system-mac 0200.0000.0001\n"
        "  redundancy all-active\n"
    )
    data = project("iosxe", native)
    assert data["nve-interface"][0]["name"] == "nve1"
    assert data["nve-interface"][0]["member-vni"] == [{"vni": 10120, "replication": "ingress"}]
    assert interface_lines("iosxe", "Port-channel100", data) == [
        "evpn ethernet-segment 1",
        " identifier type 3 system-mac 0200.0000.0001",
        " redundancy all-active",
    ]
    assert render_definitions("iosxe", data) == ""


def test_nxos_esi_requires_global_context_and_renders_canonical_port_channel():
    native = (
        "evpn multihoming\n system-mac 0200.0000.00bb\n"
        "interface port-channel 10\n ethernet-segment\n  esi system-mac 10\n"
    )
    data = project("nxos", native)
    assert interface_names(data) == {"port-channel10"}
    assert interface_lines("nxos", "port-channel10", data) == [
        "ethernet-segment",
        " esi system-mac 10",
    ]
    assert render_definitions("nxos", data) == ("evpn multihoming\n system-mac 0200.0000.00bb\n")


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "nxos",
            "nve-interface": [
                {
                    "name": "nve1",
                    "source-interface": "Loopback1",
                    "host-reachability": "bgp",
                    "member-vni": [{"vni": 3, "replication": "ingress"}],
                }
            ],
        },
        {"profile": "iosxe", "cisco-vlan-vni": [{"vlan": 20, "vni": 10020}]},
        {
            "profile": "nxos",
            "evpn-multihoming": [None],
            "cisco-esi-interface": [{"name": "Port-channel2", "discriminator": 2}],
        },
        {"profile": "nxos", "feature": ["nv-overlay", "nv-overlay"]},
        {
            "profile": "nxos",
            "feature": ["nv-overlay"],
            "nve-interface": [
                {
                    "name": "nve1",
                    "source-interface": "Loopback1",
                    "host-reachability": "bgp",
                    "member-vni": [{"vni": 16777216, "replication": "ingress-bgp"}],
                }
            ],
        },
    ],
)
def test_invalid_or_cross_profile_fabric_data_is_rejected(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_duplicate_and_unsupported_targeted_commands_fail_closed():
    with pytest.raises(ConfigError):
        project("nxos", "feature nv overlay\nfeature nv overlay\n")
    with pytest.raises(ConfigError):
        project(
            "iosxe",
            "interface nve 1\n source-interface Loopback0\n member vni 20 ingress-replication protocol bgp\n",
        )
    with pytest.raises(ConfigError):
        project(
            "nxos",
            "evpn multihoming\ninterface port-channel 10\n ethernet-segment\n  esi system-mac 10\n",
        )


def test_profile_mismatch_is_rejected_by_helpers():
    data = {"profile": "nxos", "feature": ["nv-overlay"]}
    with pytest.raises(ConfigError):
        render_definitions("iosxe", data)
    with pytest.raises(ConfigError):
        interface_lines("iosxe", "nve1", data)
    with pytest.raises(ConfigError):
        vlan_lines("iosxe", 220, data)


def test_nxos_feature_nv_overlay_alone_is_a_valid_definition():
    data = project("nxos", "feature nv overlay\n")
    assert data == {"profile": "nxos", "feature": ["nv-overlay"]}
    assert render_definitions("nxos", data) == "feature nv overlay\n"


def test_no_ip_address_is_preserved_on_nve_and_port_channel():
    iosxe = project(
        "iosxe",
        "interface nve1\n no ip address\n source-interface Loopback0\n"
        " host-reachability protocol bgp\n member vni 10120 ingress-replication\n"
        "interface Port-channel100\n no ip address\n"
        " evpn ethernet-segment 1\n  identifier type 3 system-mac 0200.0000.0001\n"
        "  redundancy all-active\n",
    )
    assert interface_lines("iosxe", "nve1", iosxe)[0] == "no ip address"
    assert interface_lines("iosxe", "Port-channel100", iosxe) == [
        "no ip address",
        "evpn ethernet-segment 1",
        " identifier type 3 system-mac 0200.0000.0001",
        " redundancy all-active",
    ]
    assert iosxe["cisco-no-ip-interface"] == [{"name": "Port-channel100", "no-ip-address": [None]}]
