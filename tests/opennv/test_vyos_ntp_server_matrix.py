"""Positive offline matrix for the pinned VyOS NTP CLI subset."""

from __future__ import annotations

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.vyos_paths import require_valid
from opennv_rosetta.vyos_tree import render as render_tree


def _round_trip(native: str):
    assert require_valid(native).valid
    model = parse("vyos", native)
    commands = translate("vyos", model)
    assert require_valid(commands).valid
    assert parse("vyos", commands) == model
    tree = render_tree(model)
    assert require_valid(tree).valid
    assert parse("vyos", tree) == model
    return model


def test_named_ipv4_ipv6_and_fqdn_servers_keep_all_per_server_flags():
    native = "\n".join(
        [
            "set service ntp server 192.0.2.10 nts",
            "set service ntp server pool.example.test pool",
            "set service ntp server 192.0.2.11 prefer",
            "set service ntp server 192.0.2.12 noselect",
            "set service ntp server 192.0.2.13 interleave",
            "set service ntp server 192.0.2.14 extfield-f323",
            "set service ntp server time.example.test",
            "set service ntp server 2001:db8::15",
            "set service ntp server 192.0.2.16 minpoll 0",
            "set service ntp server 192.0.2.16 maxpoll 0",
            "set service ntp server 192.0.2.16 presend 0",
            "set service ntp server 2001:db8::17 minpoll 24",
            "set service ntp server 2001:db8::17 maxpoll 24",
            "set service ntp server 2001:db8::17 presend 10",
        ]
    )
    _round_trip(native)


def test_multiple_independent_options_on_one_server_round_trip():
    _round_trip(
        "set service ntp server time.example.test nts\n"
        "set service ntp server time.example.test interleave\n"
        "set service ntp server time.example.test extfield-f323\n"
        "set service ntp server time.example.test minpoll 4\n"
        "set service ntp server time.example.test maxpoll 8\n"
        "set service ntp server time.example.test presend 3"
    )


def test_ptp_transport_requires_and_preserves_global_enablement():
    _round_trip(
        "set service ntp ptp\n"
        "set service ntp ptp port 10319\n"
        "set service ntp server 192.0.2.123 ptp\n"
        "set service ntp server time.example.test"
    )


@pytest.mark.parametrize("interface", ["all", "eth0"])
@pytest.mark.parametrize("receive_filter", ["all", "ntp", "ptp", "none"])
def test_hardware_timestamp_selector_and_each_receive_filter_round_trip(
    interface: str, receive_filter: str
):
    _round_trip(
        f"set service ntp timestamp interface {interface}\n"
        f"set service ntp timestamp interface {interface} receive-filter {receive_filter}\n"
        "set service ntp ptp\n"
        "set service ntp server 192.0.2.123 ptp"
    )


@pytest.mark.parametrize("leap_second", ["ignore", "smear", "system", "timezone"])
@pytest.mark.parametrize("stratum", [1, 15])
def test_clock_policy_and_local_stratum_boundaries_round_trip(leap_second: str, stratum: int):
    _round_trip(
        f"set service ntp leap-second {leap_second}\nset service ntp local-stratum {stratum}"
    )


def test_allow_client_listen_source_and_vrf_options_round_trip():
    _round_trip(
        "set vrf name NTP-MGMT table 1001\n"
        "set interfaces ethernet eth1 vrf NTP-MGMT\n"
        "set interfaces ethernet eth1 address 198.51.100.1/24\n"
        "set interfaces ethernet eth1 address 2001:db8:100::1/64\n"
        "set service ntp vrf NTP-MGMT\n"
        "set service ntp interface eth1\n"
        "set service ntp source-interface eth1\n"
        "set service ntp source-address 198.51.100.1\n"
        "set service ntp source-address 2001:db8:100::1\n"
        "set service ntp listen-address 198.51.100.1\n"
        "set service ntp listen-address 2001:db8:100::1\n"
        "set service ntp allow-client address 198.51.100.0/24\n"
        "set service ntp allow-client address 2001:db8:100::/64\n"
        "set service ntp server 198.51.100.123"
    )


@pytest.mark.parametrize(
    "native",
    [
        "set service ntp ptp\nset service ntp server 192.0.2.123 ptp",
        "set service ntp timestamp interface eth0\n"
        "set service ntp timestamp interface eth0 receive-filter ptp",
        "set service ntp local-stratum 12",
    ],
)
@pytest.mark.parametrize("target", ["eos", "iosxe", "sonic"])
def test_vyos_only_ntp_options_do_not_translate_to_other_targets(native: str, target: str):
    model = _round_trip(native)
    with pytest.raises(ConfigError):
        translate(target, model)
