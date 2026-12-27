import json
from copy import deepcopy
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, inspect, merge, parse, translate, validate
from opennv_rosetta.native import decode_json
from tools.typed_cases import vectors

FIXTURES = Path(__file__).parents[2] / "fixtures"
CASES = {p: json.loads((FIXTURES / "typed" / f"{p}.json").read_text()) for p in PLATFORMS}


@pytest.mark.parametrize("platform", PLATFORMS)
def test_vectors_current(platform):
    assert CASES[platform] == list(vectors(platform))
    assert len(CASES[platform]) == len({row["id"] for row in CASES[platform]})


@pytest.mark.parametrize(
    ("platform", "case"),
    [pytest.param(p, c, id=f"{p}-{c['id']}") for p in PLATFORMS for c in CASES[p]],
)
def test_independent_oracle(platform, case):
    expected = deepcopy(case["expected"])
    assert parse(platform, case["native"]) == expected
    native = translate(platform, expected)
    assert parse(platform, native) == expected
    assert translate(platform, parse(platform, native)) == native
    assert expected == case["expected"]


@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("target", PLATFORMS)
def test_portable_bgp(platform, target):
    src = next(row for row in CASES[platform] if row["id"] == "bgp-0")
    dst = next(row for row in CASES[target] if row["id"] == "bgp-0")
    assert parse(target, translate(target, parse(platform, src["native"]))) == dst["expected"]


@pytest.mark.parametrize(
    ("platform", "bad"),
    [
        ("ios", "hostname leaf\nusername operator secret bad\n"),
        ("ios", "hostname leaf\nhostname other"),
        ("ios", "interface Fa1\n ip address 192.0.2.1 255.0.255.0"),
        ("ios", "interface Fa1\n ip address 192.0.2.1 255.255.255.0 secondary"),
        (
            "ios",
            "interface Fa1\n ip address 192.0.2.1 255.255.255.0\n ip address 192.0.2.2 255.255.255.0",
        ),
        ("ios", "interface Fa1\n shutdown\n no shutdown"),
        ("iosxr", "interface Loopback0\n ip address 192.0.2.1/32"),
        ("iosxr", "router bgp 64512\n neighbor 192.0.2.1"),
        ("iosxr", "router static\n address-family ipv4 unicast\n  2001:db8::/64 2001:db8::1"),
        ("iosxe", "system\n site-id 1"),
        ("iosxe_sdwan", "vpn 0\n interface ge0/0"),
        ("iosxe_sdwan", "system\n system-ip 2001:db8::1"),
        ("nxos", "vlan 4095"),
        ("nxos", "vlan 0"),
        ("nxos", "interface Ethernet1/1\n vrf forwarding red"),
        ("nxos", "router bgp 42\n neighbor 192.0.2.1\n  remote-as 4294967296"),
        ("eos", "ip route 192.0.2.1/24 198.51.100.1"),
        ("eos", "ip route 192.0.2.0/24 2001:db8::1"),
        ("eos", "ip route 192.0.2.0/24 198.51.100.1\nip route 192.0.2.0/24 198.51.100.1"),
        ("eos", "interface Ethernet1\n switchport mode trunk\n switchport access vlan 12"),
        ("eos", "banner login ^C\nhostname innocent\n"),
        ("vyos", "set system host-name 'unterminated"),
        ("vyos", "delete system host-name"),
        ("vyos", "set protocols bgp system-as 0"),
        ("vyos", "set interfaces ethernet eth0 address invalid"),
        ("sonic", '{"PORT":{},"PORT":{}}'),
        ("sonic", '{"PORT":{"Ethernet0":{"admin_status":"maybe"}}}'),
        ("sonic", '{"VLAN":{"Vlan12":{"vlanid":"11"}}}'),
        ("sonic", '{"PORT":{"Ethernet0":{"mtu":"1500","other":"x"}}}'),
        ("sonic", '{"PORT":{"Ethernet0":null}}'),
        ("sonic", '{"PORT":{"Ethernet0":{"mtu":"1500","mtu":"5"}}}'),
        ("sonic", '{"PORT": {"Ethernet0": {"mtu": NaN}}}'),
        ("sonic", "[]"),
    ],
)
def test_strict_bounded_profile(platform, bad):
    with pytest.raises(ConfigError):
        parse(platform, bad)


@pytest.mark.parametrize(
    "desc",
    [
        "foo\nshutdown",
        "foo\r!",
        "$VAR",
        "x; reload",
        "quote'",
        "  leading",
        "a|b",
        "\x1b[2J",
        "x\x00",
    ],
)
def test_no_command_injection(desc):
    data = parse("ios", "interface GigabitEthernet0/1\n description before")
    data[ROOT]["interfaces"]["interface"][0]["config"]["description"] = desc
    with pytest.raises(ConfigError):
        translate("ios", data)


def test_keyed_merge():
    running = parse(
        "ios",
        "hostname old\ninterface Fa1\n mtu 1500\n description retain\ninterface Fa2\n shutdown",
    )
    original = deepcopy(running)
    delta = parse("ios", "hostname new\ninterface Fa1\n mtu 9000\ninterface Fa3\n no shutdown")
    result = merge(delta, running)
    assert running == original
    assert merge(delta, result) == result
    assert result == parse(
        "ios",
        "hostname new\ninterface Fa1\n description retain\n mtu 9000\ninterface Fa2\n shutdown\ninterface Fa3\n no shutdown",
    )


def test_mismatched_key_and_unknown_augmentation():
    model = parse("ios", "vlan 42")
    row = model[ROOT]["vlans"]["vlan"][0]
    row["config"]["vlan-id"] = 43
    with pytest.raises(ConfigError):
        validate(model)
    with pytest.raises(ConfigError):
        validate({ROOT: {"unknown": True}})
    with pytest.raises(ConfigError):
        decode_json('{"a":false,"a":true}')


def test_unrepresentable_targets():
    with pytest.raises(ConfigError):
        translate("vyos", parse("ios", "interface eth0\n no shutdown"))
    with pytest.raises(ConfigError):
        translate("sonic", parse("ios", "interface Ethernet0\n switchport mode trunk"))
    with pytest.raises(ConfigError):
        translate("iosxe", parse("iosxe_sdwan", "system\n site-id 4"))


def test_multipath_to_sonic_retains_both_hops_and_refuses_partial_interface_data():
    routes = parse("eos", "ip route 0.0.0.0/0 192.0.2.1\nip route 0.0.0.0/0 192.0.2.2")
    native = translate("sonic", routes)
    assert decode_json(native) == {
        "STATIC_ROUTE": {"0.0.0.0/0": {"nexthop": "192.0.2.1,192.0.2.2"}}
    }
    assert parse("sonic", native) == routes
    routes[ROOT]["routing"]["static-route"][0]["outgoing-interface"] = "Ethernet8"
    with pytest.raises(ConfigError):
        translate("sonic", routes)


def test_opaque_banner_does_not_create_commands():
    text = "banner motd ^C\r\nhostname fake\r\n^C\r\nhostname real\r\n"
    snap = inspect("ios", text)
    assert snap.native() == text
    assert [s.command for s in snap.statements] == ["banner motd ^C", "hostname real"]
    with pytest.raises(ConfigError):
        parse("ios", text)


def test_sensitive_error_does_not_quote_input():
    with pytest.raises(ConfigError) as err:
        parse("ios", "username lab secret private-test-token")
    assert "private-test-token" not in str(err.value)


def test_large_ordered_config():
    text = "".join(f"interface Loopback{n}\n description label-{n}\n!\n" for n in range(1000))
    data = parse("ios", text)
    assert len(data[ROOT]["interfaces"]["interface"]) == 1000
    assert translate("ios", data) == text


@settings(max_examples=50, deadline=None)
@given(
    st.ip_addresses(), st.integers(min_value=1, max_value=4294967295), st.sampled_from(PLATFORMS)
)
def test_peer_boundaries(peer, asn, platform):
    row = {
        ROOT: {
            "routing": {
                "bgp": {
                    "config": {"local-as": 64512},
                    "neighbor": [{"address": str(peer), "config": {"remote-as": asn}}],
                }
            }
        }
    }
    assert parse(platform, translate(platform, row)) == row


@pytest.mark.parametrize("platform", PLATFORMS)
def test_ntc_factory_integration(platform):
    from ntc_rosetta import get_driver

    driver = get_driver(platform, "opennv")()
    case = next(c for c in CASES[platform] if c["id"] == "hostname-edge-01")
    parsed = driver.parse(native={"dev_conf": case["native"]})
    assert parsed.raw_value() == case["expected"]
    assert parsed.peek("/opennv-rosetta:device/system/config/hostname") == "edge-01"
    assert driver.merge(case["expected"], {ROOT: {}}) == driver.translate(parsed.raw_value())
    with pytest.raises(ConfigError):
        driver.translate(parsed.raw_value(), replace=True)
    with pytest.raises(ConfigError):
        driver.parse(native={"dev_conf": case["native"]}, validate=False)
