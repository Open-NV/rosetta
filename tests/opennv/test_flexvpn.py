from types import SimpleNamespace

import pytest

from opennv_rosetta.flexvpn import Projection, render, validate
from opennv_rosetta.model import ConfigError


def stmt(command, *parents):
    return SimpleNamespace(command=command, parents=parents)


def test_ios_ipv4_flexvpn_pool_and_authorization_round_trip():
    commands = [
        "ip local pool RA-POOL 198.51.100.10 198.51.100.50",
        "pool RA-POOL",
    ]
    p = Projection("ios")
    assert p.consume(stmt(commands[0]))
    assert p.consume(stmt("crypto ikev2 authorization policy RA-AUTH"))
    assert p.consume(stmt(commands[1], "crypto ikev2 authorization policy RA-AUTH"))
    data = p.data()
    assert data == {
        "profile": "ios",
        "pool": [
            {"name": "RA-POOL", "family": "ipv4", "start": "198.51.100.10", "end": "198.51.100.50"}
        ],
        "authorization-policy": [{"name": "RA-AUTH", "ipv4-pool": "RA-POOL"}],
    }
    assert render("ios", data) == (
        "ip local pool RA-POOL 198.51.100.10 198.51.100.50\n"
        "crypto ikev2 authorization policy RA-AUTH\n pool RA-POOL\n!\n"
    )


def test_iosxe_dual_stack_policy_round_trip():
    commands = [
        "ip local pool LAB-RA 192.0.2.65 192.0.2.110",
        "ipv6 local pool LAB-V6 2001:db8:400::/56 64",
        "pool LAB-RA",
        "ipv6 pool LAB-V6",
    ]
    p = Projection("iosxe")
    assert p.consume(stmt(commands[0]))
    assert p.consume(stmt(commands[1]))
    parent = "crypto ikev2 authorization policy LAB-REMOTE"
    assert p.consume(stmt(parent))
    assert p.consume(stmt(commands[2], parent))
    assert p.consume(stmt(commands[3], parent))
    assert p.data()["authorization-policy"] == [
        {"name": "LAB-REMOTE", "ipv4-pool": "LAB-RA", "ipv6-pool": "LAB-V6"}
    ]
    assert render("iosxe", p.data()) == (
        "ip local pool LAB-RA 192.0.2.65 192.0.2.110\n"
        "ipv6 local pool LAB-V6 2001:db8:400::/56 64\n"
        "crypto ikev2 authorization policy LAB-REMOTE\n pool LAB-RA\n ipv6 pool LAB-V6\n!\n"
    )


@pytest.mark.parametrize("profile", ["iosxr", "iosxe_sdwan", "nxos", "eos", "vyos"])
def test_wrong_profiles_rejected(profile):
    with pytest.raises(ConfigError):
        Projection(profile)


@pytest.mark.parametrize(
    "profile,command,parents",
    [
        ("ios", "ipv6 local pool V6 2001:db8::/64 129", ()),
        ("iosxe", "ipv6 local pool V6 2001:db8::/129 128", ()),
        ("iosxe", "ipv6 local pool V6 2001:db8::1/64 128", ()),
        ("iosxe", "ipv6 local pool V6 2001:db8::/64 32", ()),
        ("ios", "ip local pool P 198.51.100.10 198.51.100.1", ()),
        ("ios", "ip local pool P 198.51.100.10 198.51.100.999", ()),
        ("iosxe", "pool P extra", ("crypto ikev2 authorization policy AUTH",)),
        ("iosxe", "ipv6 pool P extra", ("crypto ikev2 authorization policy AUTH",)),
    ],
)
def test_malformed_or_unsupported_cli_fails_closed(profile, command, parents):
    with pytest.raises(ConfigError):
        Projection(profile).consume(stmt(command, *parents))


def test_duplicate_pool_or_policy_family_binding_rejected():
    p = Projection("iosxe")
    assert p.consume(stmt("ip local pool P 192.0.2.1 192.0.2.10"))
    with pytest.raises(ConfigError):
        p.consume(stmt("ip local pool P 192.0.2.20 192.0.2.30"))
    parent = "crypto ikev2 authorization policy AUTH"
    assert p.consume(stmt(parent))
    assert p.consume(stmt("pool P", parent))
    with pytest.raises(ConfigError):
        p.consume(stmt("pool P", parent))


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "ios",
            "pool": [],
            "authorization-policy": [{"name": "AUTH", "ipv4-pool": "MISSING"}],
        },
        {
            "profile": "ios",
            "pool": [{"name": "P", "family": "ipv4", "start": "192.0.2.1", "end": "192.0.2.2"}],
            "authorization-policy": [{"name": "AUTH", "ipv6-pool": "P"}],
        },
        {
            "profile": "ios",
            "pool": [{"name": "P", "family": "ipv4", "start": "192.0.2.2", "end": "192.0.2.1"}],
            "authorization-policy": [],
        },
        {
            "profile": "iosxe",
            "pool": [
                {
                    "name": "V6",
                    "family": "ipv6",
                    "prefix": "2001:db8::1/64",
                    "assigned-prefix-length": 128,
                }
            ],
            "authorization-policy": [],
        },
        {
            "profile": "iosxe",
            "pool": [
                {
                    "name": "V6",
                    "family": "ipv6",
                    "prefix": "2001:db8::/64",
                    "assigned-prefix-length": True,
                }
            ],
            "authorization-policy": [],
        },
        {"profile": "ios", "pool": [], "authorization-policy": [{"name": "AUTH"}]},
    ],
)
def test_invalid_model_fails_closed(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_unrelated_global_and_interface_commands_are_not_consumed():
    p = Projection("iosxe")
    assert not p.consume(stmt("crypto ikev2 proposal RA"))
    assert not p.consume(stmt("ip local pool P 192.0.2.1 192.0.2.10", "interface Ethernet0/0"))
    assert not p.consume(
        stmt("pool P", "crypto ikev2 authorization policy AUTH", "interface Ethernet0/0")
    )
