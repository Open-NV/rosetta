"""Offline packet tests for the fixed RIPv2/RIPng lab peer helpers."""

import ipaddress
import socket
import struct

import pytest

from lab.sonic.rip.partner import peer


def rip_header(v6, command=2):
    return struct.pack("!BBH", command, 1 if v6 else 2, 0)


def rip4_route(prefix, metric=1, tag=0, next_hop="0.0.0.0"):
    net = ipaddress.IPv4Network(prefix)
    return struct.pack(
        "!HH4s4s4sI",
        2,
        tag,
        net.network_address.packed,
        net.netmask.packed,
        socket.inet_aton(next_hop),
        metric,
    )


def rip6_route(prefix, metric=1, tag=0):
    net = ipaddress.IPv6Network(prefix)
    return struct.pack("!16sHBB", net.network_address.packed, tag, net.prefixlen, metric)


@pytest.mark.parametrize("metric", [1, 16])
@pytest.mark.parametrize(
    ("v6", "prefixes", "family"),
    [
        (False, ("192.0.2.0/24", "198.18.0.0/24"), 2),
        (True, ("2001:db8:1::/64", "2001:db8:11::/64"), 1),
    ],
)
def test_offer_encodes_only_fixed_inbound_routes(v6, prefixes, family, metric):
    packet = peer.offer(v6, metric)

    assert packet[:4] == rip_header(v6)
    assert len(packet) == 4 + 2 * 20
    for index, prefix in enumerate(prefixes):
        entry = packet[4 + index * 20 : 4 + (index + 1) * 20]
        net = ipaddress.ip_network(prefix)
        if v6:
            address, tag, prefixlen, encoded_metric = struct.unpack("!16sHBB", entry)
            assert (ipaddress.IPv6Address(address), tag, prefixlen, encoded_metric) == (
                net.network_address,
                0,
                net.prefixlen,
                metric,
            )
        else:
            encoded_family, tag, address, mask, hop, encoded_metric = struct.unpack(
                "!HH4s4s4sI", entry
            )
            assert (
                encoded_family,
                tag,
                ipaddress.IPv4Address(address),
                ipaddress.IPv4Address(mask),
                hop,
                encoded_metric,
            ) == (family, 0, net.network_address, net.netmask, bytes(4), metric)


@pytest.mark.parametrize("bad_metric", [0, 2, 15, 17, True, 1.0, "1", None])
def test_offer_rejects_metrics_outside_fixed_modes(bad_metric):
    with pytest.raises(ValueError):
        peer.offer(False, bad_metric)


def test_inspect_update_accepts_allowlisted_ipv4_and_ipv6_routes():
    v4 = (
        rip_header(False)
        + rip4_route("198.51.100.0/24")
        + rip4_route("198.19.0.0/24", metric=4, next_hop="203.0.113.1")
    )
    v6 = rip_header(True) + rip6_route("2001:db8:2::/64") + rip6_route("2001:db8:22::/64", metric=4)

    assert peer.inspect_update(False, v4) == (1 << 0) | (1 << 1)
    assert peer.inspect_update(True, v6) == (1 << 2) | (1 << 3)


@pytest.mark.parametrize("v6", [False, True])
@pytest.mark.parametrize("bad_length", [0, 4, 23, 25, 43, 1505])
def test_inspect_update_rejects_invalid_lengths(v6, bad_length):
    with pytest.raises(ValueError):
        peer.inspect_update(v6, bytes(bad_length))


@pytest.mark.parametrize("v6", [False, True])
def test_inspect_update_accepts_well_formed_request_shape(v6):
    # A full-table request carries one zero-prefix entry with metric 16.
    request_entry = (
        struct.pack("!16sHBB", bytes(16), 0, 0, 16)
        if v6
        else struct.pack("!HH4s4s4sI", 0, 0, bytes(4), bytes(4), bytes(4), 16)
    )
    assert peer.inspect_update(v6, rip_header(v6, command=1) + request_entry) == 0


@pytest.mark.parametrize("v6", [False, True])
def test_inspect_update_rejects_malformed_request_entry(v6):
    # The helper should not silently accept an entry with an invalid metric.
    bad_entry = (
        struct.pack("!16sHBB", bytes(16), 0, 0, 0)
        if v6
        else struct.pack("!HH4s4s4sI", 0, 0, bytes(4), bytes(4), bytes(4), 0)
    )
    with pytest.raises(ValueError):
        peer.inspect_update(v6, rip_header(v6, command=1) + bad_entry)


@pytest.mark.parametrize("v6", [False, True])
@pytest.mark.parametrize(
    "header",
    [struct.pack("!BBH", 3, 2, 0), struct.pack("!BBH", 2, 1, 0), struct.pack("!BBH", 2, 2, 1)],
)
def test_inspect_update_rejects_wrong_command_version_or_reserved_header(v6, header):
    with pytest.raises(ValueError):
        peer.inspect_update(v6, header + bytes(20))


@pytest.mark.parametrize(
    "packet",
    [
        rip_header(False) + rip4_route("203.0.113.0/24"),
        rip_header(False) + rip4_route("198.51.100.0/24", tag=7),
        rip_header(False) + rip4_route("198.51.100.0/24", next_hop="192.0.2.1"),
    ],
)
def test_inspect_update_rejects_unsupported_ipv4_exports_tag_and_next_hop(packet):
    with pytest.raises(ValueError):
        peer.inspect_update(False, packet)


@pytest.mark.parametrize(
    "packet",
    [
        rip_header(True) + rip6_route("2001:db8:99::/64"),
        rip_header(True) + rip6_route("2001:db8:2::/64", tag=9),
        rip_header(True)
        + struct.pack("!16sHBB", ipaddress.IPv6Address("2001:db8::1").packed, 0, 129, 1),
    ],
)
def test_inspect_update_rejects_unsupported_ipv6_exports_tag_and_prefix(packet):
    with pytest.raises(ValueError):
        peer.inspect_update(True, packet)


@pytest.mark.parametrize("v6", [False, True])
def test_inspect_update_accepts_metric_16_withdrawals(v6):
    packet = rip_header(v6) + (
        rip6_route("2001:db8:99::/64", metric=16)
        if v6
        else rip4_route("203.0.113.0/24", metric=16, tag=0)
    )
    assert peer.inspect_update(v6, packet) == 0


def test_ripng_accepts_link_local_next_hop_marker_and_rejects_global_marker():
    marker = struct.pack("!16sHBB", ipaddress.IPv6Address("fe80::1").packed, 0, 0, 255)
    assert peer.inspect_update(True, rip_header(True) + marker) == 0

    bad_marker = struct.pack("!16sHBB", ipaddress.IPv6Address("2001:db8::1").packed, 0, 0, 255)
    with pytest.raises(ValueError):
        peer.inspect_update(True, rip_header(True) + bad_marker)
