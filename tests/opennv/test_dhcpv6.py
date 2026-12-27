from __future__ import annotations

import json

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate


@pytest.mark.parametrize(
    "platform,native",
    [
        (
            "iosxe",
            "interface GigabitEthernet0/0/1\n ipv6 dhcp relay destination 2001:db8:120::53\n",
        ),
        (
            "ios",
            "interface GigabitEthernet0/0\n ipv6 dhcp relay destination fe80::53 GigabitEthernet 0/1\n",
        ),
        (
            "eos",
            "interface Ethernet4\n ipv6 address 2001:db8:4::1/64\n"
            " ipv6 dhcp relay destination 2001:db8:4::53 source-address 2001:db8:4::1\n",
        ),
        (
            "nxos",
            "feature dhcp\ninterface Ethernet2/3\n ipv6 dhcp relay address 2001:db8:2::53 use-vrf BLUE\n",
        ),
        (
            "vyos",
            "set interfaces ethernet eth1 address 2001:db8:1::1/64\n"
            "set interfaces ethernet eth2 address 2001:db8:2::1/64\n"
            "set service dhcpv6-relay listen-interface eth1\n"
            "set service dhcpv6-relay listen-interface eth1 address 2001:db8:1::1\n"
            "set service dhcpv6-relay upstream-interface eth2 address 2001:db8:2::53\n"
            "set service dhcpv6-relay max-hop-count 5\n"
            "set service dhcpv6-relay use-interface-id-option\n",
        ),
        (
            "sonic",
            '{"VLAN":{"Vlan214":{"vlanid":"214"}},"DHCP_RELAY":{"Vlan214":'
            '{"dhcpv6_servers":["2001:db8:1::53","2001:db8:2::53"],'
            '"interface_id":"true","rfc6939_support":"true"}}}',
        ),
    ],
)
def test_documented_relay_profiles_roundtrip(platform, native):
    candidate = parse(platform, native)
    assert candidate[ROOT]["dhcpv6"]["relay"]
    assert parse(platform, translate(platform, candidate)) == candidate


def test_iosxe_explicit_outgoing_interface_is_preserved():
    native = "interface GigabitEthernet0/0/1\n ipv6 dhcp relay destination fe80::53 GigabitEthernet 0/0/2\n"
    candidate = parse("iosxe", native)
    row = candidate[ROOT]["dhcpv6"]["relay"][0]
    assert row["outgoing-interface"] == "GigabitEthernet0/0/2"
    assert "GigabitEthernet 0/0/2" in translate("iosxe", candidate)


def test_existing_interface_vrf_and_ipv6_address_remain_scoped():
    native = (
        "interface GigabitEthernet0/0/1\n"
        " vrf forwarding BLUE\n"
        " ipv6 address 2001:db8:120::1/64\n"
        " ipv6 dhcp relay destination 2001:db8:120::53\n"
    )
    candidate = parse("iosxe", native)
    interface = candidate[ROOT]["interfaces"]["interface"][0]
    assert interface["config"]["vrf"] == "BLUE"
    assert "2001:db8:120::1/64" in interface["config"]["address"]
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


def test_nxos_server_vrf_and_feature_prerequisite_roundtrip():
    native = "feature dhcp\ninterface Ethernet2/3\n ipv6 dhcp relay address 2001:db8:2::53 use-vrf BLUE\n"
    candidate = parse("nxos", native)
    row = candidate[ROOT]["dhcpv6"]["relay"][0]
    assert row["server-vrf"] == "BLUE"
    assert "dhcp" in candidate[ROOT]["system"]["config"]["nxos-feature"]
    assert parse("nxos", translate("nxos", candidate)) == candidate
    changed = json.loads(json.dumps(candidate))
    changed[ROOT]["system"]["config"]["nxos-feature"] = []
    with pytest.raises(ConfigError):
        validate(changed)


@pytest.mark.parametrize(
    "platform,native",
    [
        ("iosxe", "ipv6 dhcp relay destination 2001:db8::53\n"),
        (
            "iosxe",
            "interface Ethernet4\n ipv6 dhcp relay destination fe80::53\n",
        ),
        (
            "iosxe",
            "interface Ethernet4\n ipv6 dhcp relay destination 2001:db8::53 source-address 2001:db8:4::1\n",
        ),
    ],
)
def test_wrong_parent_or_profile_specific_field_fails_closed(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


def test_duplicate_cli_destinations_are_rejected():
    native = (
        "interface Ethernet4\n"
        " ipv6 dhcp relay destination 2001:db8::53\n"
        " ipv6 dhcp relay destination 2001:db8::53\n"
    )
    with pytest.raises(ConfigError):
        parse("eos", native)


def test_per_destination_option_differences_fail_closed():
    native = (
        "interface Ethernet4\n"
        " ipv6 dhcp relay destination 2001:db8::53\n"
        " ipv6 dhcp relay destination 2001:db8::54 source-address 2001:db8:4::1\n"
    )
    with pytest.raises(ConfigError):
        parse("eos", native)


def test_sonic_bad_field_and_boolean_shape_are_rejected():
    for fields in (
        {"dhcpv6_servers": ["2001:db8::53"], "extra": "x"},
        {"dhcpv6_servers": ["2001:db8::53"], "interface_id": True},
        {"dhcpv6_servers": "2001:db8::53"},
    ):
        native = json.dumps({"DHCP_RELAY": {"Vlan214": fields}})
        with pytest.raises(ConfigError):
            parse("sonic", native)


def test_candidate_mutation_and_cross_profile_translation_fail():
    candidate = parse(
        "eos",
        "interface Ethernet4\n ipv6 dhcp relay destination 2001:db8::53\n",
    )
    changed = json.loads(json.dumps(candidate))
    changed[ROOT]["dhcpv6"]["relay"][0]["servers"] = ["192.0.2.53"]
    with pytest.raises(ConfigError):
        validate(changed)
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


def test_vyos_orphan_listener_and_bad_hop_limit_are_rejected():
    with pytest.raises(ConfigError):
        parse("vyos", "set service dhcpv6-relay listen-interface eth1\n")
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            "set service dhcpv6-relay listen-interface eth1\n"
            "set service dhcpv6-relay upstream-interface eth2 address 2001:db8::53\n"
            "set service dhcpv6-relay max-hop-count 0\n",
        )


XR = """dhcp ipv6
 profile EDGE relay
  helper-address vrf default 2001:db8::53
 !
 interface TenGigE0/0/0/1 relay profile EDGE
 interface TenGigE0/0/0/2 relay profile EDGE
!
"""
MANAGED = """interface GigabitEthernet8
 vrf forwarding 2
 ipv6 address 2001:db8:2::1/64
 ipv6 dhcp relay destination vrf 1 2001:db8::53 GigabitEthernet2
!
"""


def test_xr_shared_profile_stays_under_dhcp_mode():
    model = parse("iosxr", XR)
    assert len(model[ROOT]["dhcpv6"]["relay"]) == 2
    assert translate("iosxr", model) == XR
    model[ROOT]["dhcpv6"]["relay"][1]["servers"] = ["2001:db8::54"]
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "native",
    [
        XR.replace("relay profile EDGE", "relay profile OTHER", 1),
        XR.replace("default", "BLUE"),
        XR.replace("0/0/0/2", "0/0/0/1"),
        XR.replace(" profile EDGE relay", " profile EDGE relay\n profile EDGE relay"),
        XR.replace("2001:db8::53", "fe80::53"),
        "dhcp ipv6\n",
        "dhcp ipv6\n profile EDGE relay\n  helper-address vrf default 2001:db8::53\ninterface TenGigE0/0/0/1\n dhcp ipv6 relay profile EDGE\n",
    ],
)
def test_xr_reject_unresolved_or_ambiguous_profile(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_managed_relay_addon_preserves_both_vpns_and_separate_egress():
    from opennv_rosetta import parse_cli_addon, render_cli_addon
    from opennv_rosetta.references import check_references

    model = parse("iosxe_sdwan", MANAGED)
    assert translate("iosxe_sdwan", model) == MANAGED
    assert parse_cli_addon(render_cli_addon(model)) == model
    assert {"dhcpv6-server-vrf", "dhcpv6-outgoing-interface"} <= {
        x.code for x in check_references(model)
    }
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "native",
    [
        MANAGED.replace("vrf 1 ", "vrf 512 "),
        MANAGED.replace("vrf forwarding 2", "vrf forwarding 0"),
        MANAGED.replace(" ipv6 address 2001:db8:2::1/64\n", ""),
        MANAGED.replace("GigabitEthernet2", "GigabitEthernet8"),
        MANAGED + "interface GigabitEthernet2\n vrf forwarding 3\n!\n",
    ],
)
def test_managed_relay_rejects_ambiguous_vpn_scope(native):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


@pytest.mark.parametrize("address", ["::", "::1", "ff02::1", "fe80::53%unknown", "::ffff:c000:201"])
def test_invalid_server_addresses(address):
    with pytest.raises(ConfigError):
        parse(
            "iosxe",
            f"interface GigabitEthernet1\n ipv6 dhcp relay destination {address} GigabitEthernet 2\n",
        )


def test_dual_stack_relay_uses_one_routed_interface():
    native = "interface GigabitEthernet1\n ip helper-address 192.0.2.53\n ipv6 dhcp relay destination 2001:db8::53\n!\n"
    model = parse("iosxe", native)
    emitted = translate("iosxe", model)
    assert emitted.count("interface GigabitEthernet1\n") == 1
    assert parse("iosxe", emitted) == model


def test_snooping_scope_and_relay_egress_reference_checks():
    from opennv_rosetta.references import check_references

    snoop = "ip dhcp snooping\nip dhcp snooping vlan 120\n"
    assert [i.code for i in check_references(parse("ios", snoop))] == ["snooping-vlan"]
    assert not check_references(parse("ios", "vlan 120\n!\n" + snoop))
    nx = "feature dhcp\ninterface Ethernet1/1\n ipv6 dhcp relay address 2001:db8::53 interface Ethernet 1/2\n"
    assert [i.code for i in check_references(parse("nxos", nx))] == ["dhcpv6-outgoing-interface"]
