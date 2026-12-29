from __future__ import annotations

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate

BASE = (
    "set interfaces ethernet eth1 address 2001:db8:1::1/64\n"
    "set interfaces ethernet eth2 address 2001:db8:2::1/64\n"
    "set service dhcpv6-relay upstream-interface eth2 address 2001:db8:2::53\n"
)


def test_vyos_address_leaf_declares_listener_without_bare_parent():
    native = BASE + "set service dhcpv6-relay listen-interface eth1 address 2001:db8:1::1\n"

    candidate = parse("vyos", native)
    row = candidate[ROOT]["dhcpv6"]["relay"][0]
    assert row["listen-interface"] == ["eth1"]
    assert row["listen-address"] == [{"interface": "eth1", "address": "2001:db8:1::1"}]
    assert parse("vyos", translate("vyos", candidate)) == candidate


def test_vyos_explicit_and_implicit_listener_forms_roundtrip_together():
    native = (
        BASE
        + "set interfaces ethernet eth3 address 2001:db8:3::1/64\n"
        + "set service dhcpv6-relay listen-interface eth1\n"
        + "set service dhcpv6-relay listen-interface eth3 address 2001:db8:3::1\n"
    )

    candidate = parse("vyos", native)
    assert candidate[ROOT]["dhcpv6"]["relay"][0]["listen-interface"] == ["eth1", "eth3"]
    assert parse("vyos", translate("vyos", candidate)) == candidate


@pytest.mark.parametrize(
    "listener_address",
    ["fe80::1", "2001:db8:1::2"],
)
def test_vyos_explicit_listener_address_must_be_assigned_and_global(listener_address):
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            BASE + f"set service dhcpv6-relay listen-interface eth1 address {listener_address}\n",
        )
