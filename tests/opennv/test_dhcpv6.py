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


@pytest.mark.parametrize(
    "platform,native",
    [
        (
            "ios",
            "ipv6 dhcp pool INFO\n dns-server 2001:db8::53\n domain-name lab.example.invalid\ninterface GigabitEthernet0/0\n ipv6 dhcp server INFO\n",
        ),
        (
            "iosxe",
            "ipv6 dhcp pool V6\n address prefix 2001:db8:120::/64 lifetime 3600 1800\n dns-server 2001:db8::53\ninterface GigabitEthernet0/0/1\n ipv6 dhcp server V6\n",
        ),
        ("eos", "dhcp server\n   subnet 2001:db8:100::/64\n      dns server 2001:db8:100::53\n"),
    ],
)
def test_documented_dhcpv6_server_pool_roundtrip(platform, native):
    candidate = parse(platform, native)
    assert candidate[ROOT]["dhcpv6"]["server-pool"]
    assert parse(platform, translate(platform, candidate)) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "ipv6 dhcp pool INFO\n dns-server 192.0.2.53\n",
        "ipv6 dhcp pool V6\n address prefix 2001:db8:120::/64 lifetime 1800 3600\n",
        "ipv6 dhcp pool INFO\n dns-server 2001:db8::53\ninterface GigabitEthernet0/0\n ipv6 dhcp server MISSING\n",
    ],
)
def test_invalid_dhcpv6_server_pool_is_rejected(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_server_pool_binding_and_subnet_fail_closed_on_bad_values():
    from opennv_rosetta.references import check_references

    candidate = parse(
        "ios",
        "ipv6 dhcp pool INFO\n dns-server 2001:db8::53\ninterface GigabitEthernet0/9\n ipv6 dhcp server INFO\n",
    )
    candidate[ROOT].pop("interfaces")
    assert [item.code for item in check_references(candidate)] == ["dhcpv6-server-pool-interface"]
    changed = json.loads(json.dumps(candidate))
    changed[ROOT]["dhcpv6"]["server-pool"][0]["dns-server"] = ["192.0.2.53"]
    with pytest.raises(ConfigError):
        validate(changed)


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


def test_eos_ipv6_server_global_and_subnet_share_one_parent_with_ipv4_and_keep_relay():
    text = """dhcp server
   dns server ipv6 2001:db8:5::53 2001:db8:5::54
   dns server ipv4 192.0.2.53
   subnet 192.0.2.0/24
      range 192.0.2.120 192.0.2.160
   subnet 2001:db8:100::/64
      dns server 2001:db8:100::53
   subnet 2001:db8:200::/64
      dns server 2001:db8:200::53
interface Ethernet1
 ipv6 dhcp relay destination 2001:db8:50::53
"""
    data = parse("eos", text)
    service = data[ROOT]["dhcpv6"]
    assert service["eos-global-dns-server"] == ["2001:db8:5::53", "2001:db8:5::54"]
    assert len(service["server-pool"]) == 2
    assert service["relay"][0]["interface"] == "Ethernet1"
    result = translate("eos", data)
    assert result.count("dhcp server\n") == 1
    assert result.index("dns server ipv6") < result.index("subnet ")
    assert parse("eos", result) == data


@pytest.mark.parametrize("value", ["-test.example", "a..b", "x" * 64 + ".test", "test-.com"])
def test_bad_pool_domain(value):
    with pytest.raises(ConfigError):
        parse("ios", f"ipv6 dhcp pool LAB\n domain-name {value}\n")


@pytest.mark.parametrize(
    "pool_update",
    [
        {"mode": "stateful"},
        {"dns-server": [["not-an-address"]]},
        {"domain-name": 25},
        {"interfaces": ["GigabitEthernet1", "GigabitEthernet1"]},
        {"interfaces": []},
        {"unexpected": False},
    ],
)
def test_pool_malformed_model(pool_update):
    m = parse("ios", "ipv6 dhcp pool INFO\n dns-server 2001:db8::53\n")
    m[ROOT]["dhcpv6"]["server-pool"][0].update(pool_update)
    with pytest.raises(ConfigError):
        validate(m)


@pytest.mark.parametrize("lifetime", [True, 0, -1, 2**32, 100])
def test_stateful_lifetime_model_bounds(lifetime):
    data = parse("iosxe", "ipv6 dhcp pool LAB\n address prefix 2001:db8:17::/64 lifetime 600 300\n")
    data[ROOT]["dhcpv6"]["server-pool"][0]["address-prefix"][0]["valid-lifetime"] = lifetime
    with pytest.raises(ConfigError):
        validate(data)


def test_server_plus_relay_scopes():
    text = """ipv6 dhcp pool SITE
 domain-name lab.example
interface GigabitEthernet1
 ipv6 dhcp server SITE
interface GigabitEthernet2
 ipv6 dhcp relay destination 2001:db8:5::1
"""
    model = parse("iosxe", text)
    assert parse("iosxe", translate("iosxe", model)) == model
    with pytest.raises(ConfigError):
        parse("iosxe", text.replace("interface GigabitEthernet2\n", ""))
    with pytest.raises(ConfigError):
        translate("ios", model)


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_server_prefix_lifetimes_use_distinct_ordered_entries(platform):
    from opennv_rosetta import check_device

    text = """ipv6 dhcp pool DHCP6
 address prefix 2001:db8:1::/64
 address prefix 2001:db8:2::/64 lifetime infinite
 address prefix 2001:db8:3::/64 lifetime 3600 1800
"""
    expected = [
        {"prefix": "2001:db8:1::/64"},
        {"prefix": "2001:db8:2::/64", "infinite": True},
        {"prefix": "2001:db8:3::/64", "valid-lifetime": 3600, "preferred-lifetime": 1800},
    ]
    data = parse(platform, text)
    assert data[ROOT]["dhcpv6"]["server-pool"][0]["address-prefix"] == expected
    assert parse(platform, translate(platform, data)) == data
    assert (
        "dhcp-server-allocation-and-binding-review-required"
        in check_device(platform, text).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse(platform, text.replace("db8:3::", "db8:2::"))


@pytest.mark.parametrize(
    "invalid",
    [
        {"infinite": False},
        {"valid-lifetime": 300},
        {"preferred-lifetime": 300},
        {"infinite": True, "valid-lifetime": 300, "preferred-lifetime": 100},
        {"prefix": "2001:db8:3::1/64"},
    ],
)
def test_dhcpv6_prefix_choice_enforced(invalid):
    model = parse("ios", "ipv6 dhcp pool TEST\n address prefix 2001:db8:3::/64\n")
    model[ROOT]["dhcpv6"]["server-pool"][0]["address-prefix"][0].update(invalid)
    with pytest.raises(ConfigError):
        validate(model)


PD = """ipv6 dhcp pool ACCESS
 prefix-delegation pool BRANCH lifetime 7200 3600
interface GigabitEthernet0/0/1
 ipv6 dhcp server ACCESS
!
ipv6 local pool BRANCH 2001:db8:1000::/40 56
"""


def test_delegation_keeps_prefix_size_and_pool_link():
    candidate = parse("iosxe", PD)
    subtree = candidate[ROOT]["dhcpv6"]
    assert subtree["local-pool"] == [
        {"name": "BRANCH", "prefix": "2001:db8:1000::/40", "delegated-length": 56}
    ]
    assert subtree["server-pool"][0]["prefix-delegation"] == {
        "local-pool": "BRANCH",
        "valid-lifetime": 7200,
        "preferred-lifetime": 3600,
    }
    assert parse("iosxe", translate("iosxe", candidate)) == candidate
    for target in ("ios", "iosxe_sdwan", "eos", "iosxr", "nxos", "vyos", "sonic"):
        with pytest.raises(ConfigError):
            translate(target, candidate)


@pytest.mark.parametrize(
    "text",
    [
        PD.replace("pool BRANCH lifetime", "pool MISSING lifetime"),
        PD.replace("/40 56", "/40 40"),
        PD.replace("/40 56", "/40 39"),
        PD.replace("/40 56", "/40 129"),
        PD.replace("7200 3600", "7200 7201"),
        PD.replace("1000::/40", "1001::/40"),
        PD + "ipv6 local pool BRANCH 2001:db8:2200::/40 48\n",
        PD
        + "ipv6 local pool SECOND 2001:db8:1000::/48 56\nipv6 dhcp pool ALT\n prefix-delegation pool SECOND lifetime 7200 3600\n",
    ],
)
def test_delegation_rejects_bad_pool_relationships(text):
    with pytest.raises(ConfigError):
        parse("iosxe", text)


@pytest.mark.parametrize(
    "pool_lines,expected_pool",
    [
        (
            " dns-server 2001:db8::53\n domain-name example.com\n",
            {"dns-server": ["2001:db8::53"], "domain-name": "example.com"},
        ),
        (
            " address prefix 2001:db8:25::/64 lifetime 3600 1800\n dns-server 2001:db8::53\n",
            {
                "mode": "stateful",
                "address-prefix": [
                    {
                        "prefix": "2001:db8:25::/64",
                        "valid-lifetime": 3600,
                        "preferred-lifetime": 1800,
                    }
                ],
                "dns-server": ["2001:db8::53"],
            },
        ),
    ],
)
def test_managed_sdwan_dhcpv6_server_pool_roundtrip(pool_lines, expected_pool):
    name = "MEDHCP6-25"
    native = (
        "interface GigabitEthernet2\n"
        " vrf forwarding 25\n"
        " ipv6 address 2001:db8:25::1/64\n"
        f" ipv6 dhcp server {name}\n"
        f"ipv6 dhcp pool {name}\n" + pool_lines
    )
    candidate = parse("iosxe_sdwan", native)
    pool = candidate[ROOT]["dhcpv6"]["server-pool"][0]
    assert pool == {
        "profile": "iosxe_sdwan",
        "name": name,
        "interfaces": ["GigabitEthernet2"],
        "service-vpn": "25",
        **expected_pool,
    }
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", candidate)) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "ipv6 dhcp pool MISSING-VPN\n dns-server 2001:db8::53\n"
        "interface GigabitEthernet2\n ipv6 dhcp server MISSING-VPN\n",
        "interface GigabitEthernet2\n vrf forwarding 512\n ipv6 address 2001:db8::1/64\n"
        " ipv6 dhcp server BAD-VPN\nipv6 dhcp pool BAD-VPN\n dns-server 2001:db8::53\n",
        "interface GigabitEthernet2\n vrf forwarding 25\n ipv6 address 2001:db8::1/64\n"
        " ipv6 dhcp server V6\ninterface GigabitEthernet3\n vrf forwarding 26\n"
        " ipv6 address 2001:db8:1::1/64\n ipv6 dhcp server V6\nipv6 dhcp pool V6\n"
        " dns-server 2001:db8::53\n",
    ],
)
def test_managed_dhcpv6_requires_resolved_pool_and_consistent_service_vpn(native):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


def test_managed_dhcpv6_pool_service_vpn_is_profile_bound():
    native = (
        "interface GigabitEthernet2\n vrf forwarding 25\n ipv6 address 2001:db8::1/64\n"
        " ipv6 dhcp server V6\nipv6 dhcp pool V6\n dns-server 2001:db8::53\n"
    )
    candidate = parse("iosxe_sdwan", native)
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)
    changed = json.loads(json.dumps(candidate))
    changed[ROOT]["dhcpv6"]["server-pool"][0]["service-vpn"] = "512"
    with pytest.raises(ConfigError):
        validate(changed)


def test_managed_server_binding_requires_ipv6_ethernet_attachment():
    with pytest.raises(ConfigError):
        parse(
            "iosxe_sdwan",
            "interface Loopback10\n vrf forwarding 25\n ipv6 address 2001:db8::1/64\n"
            " ipv6 dhcp server V6\nipv6 dhcp pool V6\n dns-server 2001:db8::53\n",
        )
    with pytest.raises(ConfigError):
        parse(
            "iosxe_sdwan",
            "interface GigabitEthernet2\n vrf forwarding 25\n ipv6 dhcp server V6\n"
            "ipv6 dhcp pool V6\n dns-server 2001:db8::53\n",
        )
