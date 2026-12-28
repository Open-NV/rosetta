"""RPKI cache connection projection tests. No cache or router is contacted."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.rpki import Projection, render, validate

CASES = {
    "iosxe": "router bgp 64512\n bgp rpki server tcp 192.0.2.90 port 323 refresh 600\n",
    "iosxr": (
        "router bgp 64512\n rpki server 192.0.2.50\n  transport tcp port 3323\n  preference 1\n"
    ),
    "nxos": (
        "router bgp 64512\n rpki cache 192.0.2.32\n  description rosetta-synthetic-rtr-cache\n"
    ),
    "eos": "router bgp 64512\n   rpki cache LAB-RPKI\n      host 192.0.2.60\n",
    "vyos": (
        "set protocols rpki cache '192.0.2.20' port '3323'\n"
        "set protocols rpki cache '192.0.2.20' preference '100'\n"
        "set protocols rpki polling-period '600'\n"
    ),
}


def project(profile, native):
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    return projection.data()


@pytest.mark.parametrize("profile", CASES)
def test_current_native_examples_project_and_render(profile):
    data = project(profile, CASES[profile])
    assert data is not None
    validate(data)
    # render() is a fragment below router BGP for CLI profiles. VyOS output is
    # already complete. Reparse after adding the parent that the BGP renderer owns.
    native = render(profile, data)
    if profile != "vyos":
        native = "router bgp 64512\n" + "".join(" " + line + "\n" for line in native.splitlines())
    assert project(profile, native) == data


def test_iosxe_requires_documented_refresh_argument():
    with pytest.raises(ConfigError):
        project("iosxe", "router bgp 64512\n bgp rpki server tcp 192.0.2.90 port 323\n")


def test_iosxe_ipv6_cache_is_canonicalized():
    data = project(
        "iosxe",
        "router bgp 64512\n bgp rpki server tcp 2001:0db8::90 port 323 refresh 600\n",
    )
    assert data["cache"][0]["address"] == "2001:db8::90"


def test_local_cache_loopback_and_xr_source_interface_are_supported():
    data = project(
        "iosxr",
        "router bgp 64512\n rpki server 127.0.0.1\n"
        "  transport tcp port 3323\n"
        "  bind-source interface TenGigE0/0/0/1\n"
        "  preference 1\n",
    )
    assert data["cache"][0]["address"] == "127.0.0.1"
    assert data["cache"][0]["bind-source"] == "TenGigE0/0/0/1"


@pytest.mark.parametrize(
    "native",
    [
        "router bgp 64512\n bgp rpki server udp 192.0.2.90 port 323 refresh 600\n",
        "router bgp 64512\n bgp rpki server tcp 224.0.0.1 port 323 refresh 600\n",
        "router bgp 64512\n bgp rpki server tcp 192.0.2.90 port 0 refresh 600\n",
        "router bgp 64512\n bgp rpki server tcp 192.0.2.90 port 323 refresh 0\n",
        "router bgp 64512\n bgp rpki server tcp 192.0.2.90 port 323 refresh 600\n"
        " bgp rpki server tcp 192.0.2.90 port 323 refresh 600\n",
    ],
)
def test_invalid_iosxe_settings_rejected(native):
    with pytest.raises(ConfigError):
        project("iosxe", native)


def test_cli_statements_require_exact_bgp_ancestry():
    for profile, native in (
        ("iosxr", "router bgp 64512\n address-family ipv4 unicast\n  rpki server 192.0.2.50\n"),
        ("nxos", "router ospf 10\n rpki cache 192.0.2.32\n"),
        ("eos", "router bgp 64512\n address-family ipv4\n  rpki cache LAB\n"),
    ):
        with pytest.raises(ConfigError):
            project(profile, native)


@pytest.mark.parametrize(
    "native",
    [
        "router bgp 64512\n rpki server 192.0.2.50\n",
        "router bgp 64512\n rpki server 192.0.2.50\n  transport ssh port 22\n",
        "router bgp 64512\n rpki server 192.0.2.50\n  transport tcp port 3323\n  preference 11\n",
        "router bgp 64512\n rpki server 192.0.2.50\n  transport tcp port 3323\n  password never-model-this\n",
        "router bgp 64512\n rpki server 192.0.2.50\n  transport tcp port 3323\n"
        " rpki server 192.0.2.50\n  transport tcp port 3324\n",
    ],
)
def test_invalid_xr_scope_and_transport_rejected(native):
    with pytest.raises(ConfigError):
        project("iosxr", native)


def test_nxos_cache_parameters_are_distinct_from_validation_policy():
    native = (
        "router bgp 64512\n rpki cache 192.0.2.32\n"
        "  description synthetic-cache\n  transport tcp port 3323\n"
        "  refresh-interval 60\n  retry-interval 30\n  expiry-interval 1200\n  vrf LAB\n"
    )
    data = project("nxos", native)
    assert data["cache"][0] == {
        "id": "192.0.2.32",
        "address": "192.0.2.32",
        "description": "synthetic-cache",
        "port": 3323,
        "refresh-interval": 60,
        "retry-interval": 30,
        "expiry-interval": 1200,
        "vrf": "LAB",
    }
    assert "origin-as validate" not in render("nxos", data)


def test_vyos_requires_port_and_preference_per_cache():
    with pytest.raises(ConfigError):
        project("vyos", "set protocols rpki cache '192.0.2.20' port '3323'\n")
    with pytest.raises(ConfigError):
        project("vyos", "set protocols rpki cache '192.0.2.20' preference '100'\n")


def test_vyos_duplicate_preference_and_unknown_or_delete_paths_fail_closed():
    with pytest.raises(ConfigError):
        project(
            "vyos",
            "set protocols rpki cache '192.0.2.20' port '3323'\n"
            "set protocols rpki cache '192.0.2.20' preference '100'\n"
            "set protocols rpki cache '192.0.2.21' port '3323'\n"
            "set protocols rpki cache '192.0.2.21' preference '100'\n",
        )
    for line in (
        "delete protocols rpki cache '192.0.2.20'\n",
        "set protocols rpki cache '192.0.2.20' ssh username 'lab'\n",
        "set protocols rpki polling-period '0'\n",
    ):
        with pytest.raises(ConfigError):
            project("vyos", line)


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "iosxe",
            "cache": [
                {
                    "id": "192.0.2.1",
                    "address": "192.0.2.1",
                    "port": 323,
                    "refresh": 600,
                    "unknown": "x",
                }
            ],
        },
        {
            "profile": "eos",
            "cache": [{"id": "LAB", "address": "192.0.2.1"}, {"id": "LAB", "address": "192.0.2.2"}],
        },
        {
            "profile": "iosxr",
            "cache": [
                {
                    "id": "192.0.2.1",
                    "address": "192.0.2.1",
                    "port": 3323,
                    "transport": "tcp",
                    "preference": True,
                }
            ],
        },
        {
            "profile": "nxos",
            "cache": [{"id": "192.0.2.1", "address": "192.0.2.1", "description": "bad;command"}],
        },
    ],
)
def test_invalid_typed_data_rejected(data):
    with pytest.raises(ConfigError):
        validate(data)
