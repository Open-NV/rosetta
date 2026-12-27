import json

import pytest

from opennv_rosetta import ConfigError, translate, validate
from opennv_rosetta import parse as parse_config
from opennv_rosetta.dhcp_relay import parse, render


def round_trip(platform, native):
    model = parse(platform, native)
    assert parse(platform, render(platform, model)) == model
    return model


def test_ios_helper_preserves_udp_broadcast_helper_semantics_and_repeated_servers():
    native = "interface Vlan120\n ip helper-address 192.0.2.53\n ip helper-address 192.0.2.54\n"
    model = round_trip("ios", native)
    row = model["relay"][0]
    assert row == {
        "profile": "ios",
        "kind": "udp-broadcast-helper",
        "interface": "Vlan120",
        "family": 4,
        "servers": ["192.0.2.53", "192.0.2.54"],
    }


def test_xe_preserves_server_vrf_client_interface_vrf_and_global_source():
    native = (
        "ip dhcp-relay source-interface Loopback0\n"
        "interface Vlan120\n vrf forwarding CLIENTS\n"
        " ip helper-address vrf SERVERS 192.0.2.53\n"
    )
    model = round_trip("iosxe", native)
    assert model["global"] == {"profile": "iosxe", "source-interface": "Loopback0"}
    assert model["relay"][0]["interface-vrf"] == "CLIENTS"
    assert model["relay"][0]["server-vrf"] == "SERVERS"


def test_xe_preserves_spaced_interface_type_and_number_source_syntax():
    native = (
        "ip dhcp-relay source-interface loopback 0\n"
        "interface Vlan120\n ip helper-address 192.0.2.53\n"
    )
    model = round_trip("iosxe", native)
    assert model["global"]["source-interface"] == "loopback 0"
    assert parse("iosxe", render("iosxe", model)) == model


def test_managed_xe_rejects_helper_vrf_outside_qualified_profile():
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "interface GigabitEthernet3\n ip helper-address vrf BLUE 192.0.2.53\n")


def test_eos_dhcp_helper_keeps_explicit_vrf_and_source():
    native = (
        "interface Vlan120\n ip helper-address 192.0.2.53 vrf SERVER source-interface Loopback0\n"
    )
    row = round_trip("eos", native)["relay"][0]
    assert row["kind"] == "dhcpv4-relay"
    assert row["server-vrf"] == "SERVER"
    assert row["source-interface"] == "Loopback0"


def test_nxos_requires_dhcp_feature_and_preserves_source_scope():
    native = (
        "feature dhcp\n"
        "ip dhcp relay source-interface loopback0\n"
        "interface Vlan120\n ip dhcp relay address 192.0.2.53 use-vrf SERVERS\n"
    )
    model = round_trip("nxos", native)
    assert model["global"] == {"profile": "nxos", "source-interface": "loopback0"}
    assert model["relay"][0]["server-vrf"] == "SERVERS"
    with pytest.raises(ConfigError):
        parse("nxos", "interface Vlan120\n ip dhcp relay address 192.0.2.53\n")


def test_vyos_service_relay_keeps_listener_upstream_and_policy():
    native = (
        "set service dhcp-relay listen-interface eth1\n"
        "set service dhcp-relay upstream-interface eth2\n"
        "set service dhcp-relay server 192.0.2.53\n"
        "set service dhcp-relay relay-options hop-count 8\n"
        "set service dhcp-relay relay-options relay-agents-packets discard\n"
    )
    row = round_trip("vyos", native)["relay"][0]
    assert row["listen-interface"] == ["eth1"]
    assert row["upstream-interface"] == ["eth2"]
    assert row["hop-count"] == 8
    assert row["relay-agents-packets"] == "discard"


def test_sonic_config_db_dhcp_relay_round_trip():
    native = json.dumps({"DHCPV4_RELAY": {"Vlan120": {"dhcpv4_servers": "192.0.2.53,192.0.2.54"}}})
    row = round_trip("sonic", native)["relay"][0]
    assert row["servers"] == ["192.0.2.53", "192.0.2.54"]
    assert row["kind"] == "dhcpv4-relay"


@pytest.mark.parametrize(
    ("platform", "native"),
    [
        ("ios", "interface Vlan1\n ip helper-address 192.0.2.1\n ip forward-protocol udp 4000\n"),
        ("ios", "interface Vlan1\n ip helper-address 192.0.2.1\n ip helper-address 192.0.2.1\n"),
        ("eos", "interface Vlan1\n ip helper-address 192.0.2.1 source-address not-an-ip\n"),
        ("nxos", "feature dhcp\ninterface Vlan1\n ip dhcp relay address 192.0.2.256\n"),
        ("nxos", "feature dhcp\ninterface Vlan1\n ip dhcp relay source-interface loopback0\n"),
        (
            "nxos",
            "feature dhcp\ninterface Vlan1\n ip dhcp relay address 192.0.2.1 use-vrf BLUE\n ip dhcp relay address 192.0.2.2\n",
        ),
        (
            "iosxe",
            "interface Vlan1\n ip helper-address vrf BLUE 192.0.2.1\n ip helper-address 192.0.2.2\n",
        ),
        (
            "vyos",
            "set service dhcp-relay listen-interface eth1\nset service dhcp-relay server 192.0.2.1\n",
        ),
        ("sonic", '{"DHCPV4_RELAY":{"Vlan4095":{"dhcpv4_servers":"192.0.2.1"}}}'),
        ("sonic", '{"DHCPV4_RELAY":{"Vlan1":{"dhcpv4_servers":true}}}'),
        ("sonic", '{"DHCPV4_RELAY":{"Vlan1":{"dhcpv4_servers":"192.0.2.1","server_vrf":"BLUE"}}}'),
    ],
)
def test_unsupported_or_ambiguous_relay_configs_reject(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


def test_generic_udp_helper_cannot_be_rendered_as_dhcp_only_relay():
    ios = parse("ios", "interface Vlan1\n ip helper-address 192.0.2.1\n")
    with pytest.raises(ConfigError):
        render("nxos", ios)


@pytest.mark.parametrize("vrf", [None, "0", "00", "0512", "512", "65531", "65536", "red"])
def test_managed_xe_requires_service_vpn(vrf):
    native = "interface GigabitEthernet3\n"
    if vrf is not None:
        native += f" vrf forwarding {vrf}\n"
    native += " ip helper-address 192.0.2.53\n"
    with pytest.raises(ConfigError):
        parse_config("iosxe_sdwan", native)


@pytest.mark.parametrize("vpn", ["1", "10", "511", "513", "65530"])
def test_managed_xe_service_vpn_full_candidate_round_trip(vpn):
    native = f"interface GigabitEthernet3\n vrf forwarding {vpn}\n ip helper-address 192.0.2.53\n"
    candidate = parse_config("iosxe_sdwan", native)
    row = candidate["opennv-rosetta:device"]["dhcp-relay"]["relay"][0]
    assert row["kind"] == "udp-broadcast-helper"
    assert row["interface-vrf"] == vpn
    assert parse_config("iosxe_sdwan", translate("iosxe_sdwan", candidate)) == candidate


def test_profile_kind_mismatch_fails_candidate_validation():
    candidate = parse_config("ios", "interface Vlan120\n ip helper-address 192.0.2.53\n")
    row = candidate["opennv-rosetta:device"]["dhcp-relay"]["relay"][0]
    row["kind"] = "dhcpv4-relay"
    with pytest.raises(ConfigError):
        validate(candidate)


def test_nxos_candidate_requires_dhcp_feature():
    candidate = parse_config(
        "nxos", "feature dhcp\ninterface Vlan120\n ip dhcp relay address 192.0.2.53\n"
    )
    del candidate["opennv-rosetta:device"]["system"]
    with pytest.raises(ConfigError):
        validate(candidate)


def test_interface_vrf_is_rendered_once_before_interface_addresses():
    native = (
        "interface Vlan120\n"
        " vrf forwarding CLIENTS\n"
        " ip address 192.0.2.1 255.255.255.0\n"
        " ip helper-address vrf SERVERS 192.0.2.53\n"
    )
    candidate = parse_config("iosxe", native)
    translated = translate("iosxe", candidate)
    interface_body = translated.split("interface Vlan120\n", 1)[1].split("!", 1)[0]
    assert interface_body.count("vrf forwarding CLIENTS") == 1
    assert interface_body.index("vrf forwarding CLIENTS") < interface_body.index("ip address")
    assert "ip helper-address vrf SERVERS 192.0.2.53" in interface_body


def test_interface_context_does_not_leak_into_later_global_config():
    native = (
        "interface Vlan1\n ip helper-address 192.0.2.1\n"
        "router ospf 10\n ip helper-address 192.0.2.2\n"
    )
    with pytest.raises(ConfigError):
        parse_config("ios", native)
