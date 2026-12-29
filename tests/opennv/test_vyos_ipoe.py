"""Typed VyOS rolling local IPoE subscriber configuration checks."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_ipoe import Projection, render


def project(native):
    projection = Projection("vyos")
    for statement in inspect("vyos", native).statements:
        projection.consume(statement)
    return projection.data()


BASE = """set service ipoe-server authentication mode local
set service ipoe-server interface eth0 mode l2
set service ipoe-server interface eth0 network shared
set service ipoe-server interface eth0 start-session dhcp
set service ipoe-server client-ip-pool IPOE-LAB range 192.0.2.100-192.0.2.199
set service ipoe-server default-pool IPOE-LAB
set service ipoe-server gateway-address 192.0.2.1/24
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10 ip-address 192.0.2.50
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10 rate-limit download 50000
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10 rate-limit upload 10000
"""


def test_documented_shared_l2_local_client_with_pool_gateway_and_rate_pair_round_trips():
    model = project(BASE)
    assert model == {
        "profile": "vyos",
        "authentication-mode": "local",
        "interface": [{"name": "eth0", "mode": "l2", "network": "shared", "start-session": "dhcp"}],
        "client-ip-pool": [{"name": "IPOE-LAB", "range": ["192.0.2.100-192.0.2.199"]}],
        "default-pool": "IPOE-LAB",
        "gateway-address": ["192.0.2.1/24"],
        "ipoe-client": [
            {
                "interface": "eth0",
                "mac": "02:00:00:00:00:10",
                "ip-address": "192.0.2.50",
                "rate-limit": {"download": 50000, "upload": 10000},
            }
        ],
    }
    assert project(render("vyos", model)) == model


def test_client_subnet_is_an_alternative_local_address_source():
    native = """set service ipoe-server authentication mode local
set service ipoe-server interface eth0 mode l2
set service ipoe-server interface eth0 network shared
set service ipoe-server interface eth0 start-session dhcp
set service ipoe-server interface eth0 client-subnet 198.51.100.0/24
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:11 ip-address 198.51.100.10
"""
    model = project(native)
    assert "default-pool" not in model
    assert "client-ip-pool" not in model
    assert "gateway-address" not in model
    assert model["interface"][0]["client-subnet"] == "198.51.100.0/24"
    assert project(render("vyos", model)) == model


def test_multiple_local_macs_preserve_independent_rates_and_fixed_addresses():
    native = (
        BASE
        + """set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:11 ip-address 192.0.2.51
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:11 rate-limit download 70000
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:11 rate-limit upload 20000
"""
    )
    model = project(native)
    assert len(model["ipoe-client"]) == 2
    assert model["ipoe-client"][1]["rate-limit"] == {"download": 70000, "upload": 20000}
    assert project(render("vyos", model)) == model


def test_empty_or_unrelated_input_returns_none():
    assert project("") is None
    assert project("set interfaces ethernet eth0 address 192.0.2.1/24\n") is None


@pytest.mark.parametrize(
    "native",
    [
        BASE.replace("authentication mode local", "authentication mode noauth"),
        BASE.replace("interface eth0 mode l2", "interface eth0 mode l3"),
        BASE.replace("interface eth0 network shared", "interface eth0 network vlan"),
        BASE.replace("interface eth0 start-session dhcp", "interface eth0 start-session auto"),
        BASE.replace("rate-limit upload 10000\n", ""),
        BASE.replace("default-pool IPOE-LAB\n", "default-pool MISSING\n"),
        BASE.replace("ip-address 192.0.2.50", "ip-address 198.51.100.10"),
        BASE.replace("02:00:00:00:00:10", "invalid-mac"),
    ],
)
def test_unsupported_or_invalid_forms_reject(native):
    with pytest.raises(ConfigError):
        project(native)


def test_duplicate_interface_mac_pair_rejects_even_if_addresses_differ():
    with pytest.raises(ConfigError):
        project(
            BASE
            + "set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10 ip-address 192.0.2.51\n"
        )


def test_local_auth_requires_an_address_source():
    native = """set service ipoe-server authentication mode local
set service ipoe-server interface eth0 mode l2
set service ipoe-server interface eth0 network shared
set service ipoe-server interface eth0 start-session dhcp
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10 ip-address 192.0.2.50
"""
    with pytest.raises(ConfigError, match="client-subnet"):
        project(native)


@pytest.mark.parametrize(
    "native",
    [
        BASE.replace("192.0.2.100-192.0.2.199", "192.0.2.50-192.0.2.199"),
        BASE.replace("192.0.2.1/24", "192.0.2.150/24"),
        BASE.replace("192.0.2.100-192.0.2.199", "192.0.2.100"),
        BASE.replace("rate-limit download 50000", "rate-limit download nope"),
        BASE.replace("02:00:00:00:00:10", "00:00:00:00:00:00"),
        BASE.replace("02:00:00:00:00:10", "01:00:00:00:00:10"),
    ],
)
def test_address_pool_gateway_mac_and_rate_safety(native):
    with pytest.raises(ConfigError):
        project(native)


@pytest.mark.parametrize("reserved", ["198.51.100.0", "198.51.100.1", "198.51.100.255"])
def test_client_subnet_network_router_and_broadcast_addresses_are_reserved(reserved):
    native = f"""set service ipoe-server authentication mode local
set service ipoe-server interface eth0 mode l2
set service ipoe-server interface eth0 network shared
set service ipoe-server interface eth0 start-session dhcp
set service ipoe-server interface eth0 client-subnet 198.51.100.0/24
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:11 ip-address {reserved}
"""
    with pytest.raises(ConfigError):
        project(native)


def test_omitted_default_local_is_inferred_but_delete_statements_reject():
    missing_mode = BASE.replace("set service ipoe-server authentication mode local\n", "")
    assert project(missing_mode)["authentication-mode"] == "local"
    with pytest.raises(ConfigError):
        project("delete service ipoe-server authentication mode local\n")


def test_documented_local_and_interface_defaults_are_inferred_with_real_node_evidence():
    native = """set service ipoe-server interface eth0
set service ipoe-server interface eth0 client-subnet 198.51.100.0/24
set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:11 ip-address 198.51.100.10
"""
    model = project(native)
    assert model["authentication-mode"] == "local"
    assert model["interface"] == [
        {
            "name": "eth0",
            "mode": "l2",
            "network": "shared",
            "start-session": "dhcp",
            "client-subnet": "198.51.100.0/24",
        }
    ]
    emitted = render("vyos", model)
    assert "set service ipoe-server authentication mode local" in emitted
    assert "set service ipoe-server interface eth0 mode l2" in emitted
    assert "set service ipoe-server interface eth0 network shared" in emitted
    assert "set service ipoe-server interface eth0 start-session dhcp" in emitted
    assert project(emitted) == model


def test_authentication_mode_is_not_inferred_without_local_mac_evidence():
    native = """set service ipoe-server interface eth0 mode l2
set service ipoe-server interface eth0 network shared
set service ipoe-server interface eth0 start-session dhcp
set service ipoe-server interface eth0 client-subnet 198.51.100.0/24
"""
    with pytest.raises(ConfigError):
        project(native)


def test_explicit_typed_model_requires_auth_mode_and_canonical_mac():
    model = project(BASE)
    missing = dict(model)
    missing.pop("authentication-mode")
    with pytest.raises(ConfigError):
        from opennv_rosetta.vyos_ipoe import validate

        validate(missing)
    uppercase = dict(model)
    uppercase["ipoe-client"] = [{**model["ipoe-client"][0], "mac": "02:00:00:00:00:AB"}]
    with pytest.raises(ConfigError):
        validate(uppercase)


def test_typed_collections_and_default_pool_null_are_rejected():
    from opennv_rosetta.vyos_ipoe import validate

    candidate = project(BASE)
    for change in (
        {**candidate, "interface": []},
        {**candidate, "ipoe-client": []},
        {**candidate, "default-pool": None},
    ):
        with pytest.raises(ConfigError):
            validate(change)
