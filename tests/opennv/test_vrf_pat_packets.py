"""Wire-level checks for the two-VRF PAT packet fixture."""

import socket
import struct

import pytest

from lab.c8000v import vrf_pat_peer

CLIENT = "192.0.2.21"
REMOTE = "198.51.100.10"
PUBLIC = "198.51.100.1"
CLIENT_PORT = 45000
REMOTE_PORT = 9500
PUBLIC_PORTS = {10: 5062, 20: 5063}


def _sum16(data):
    if len(data) % 2:
        data += b"\0"
    words = struct.unpack("!" + "H" * (len(data) // 2), data)
    total = sum(words)
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def _decode(raw):
    assert len(raw) >= 14
    outer_type = int.from_bytes(raw[12:14], "big")
    if outer_type == 0x8100:
        assert len(raw) >= 18
        vlan = int.from_bytes(raw[14:16], "big") & 0x0FFF
        assert int.from_bytes(raw[16:18], "big") == 0x0800
        offset = 18
    else:
        vlan = None
        assert outer_type == 0x0800
        offset = 14

    ip = raw[offset:]
    assert len(ip) >= 28
    ihl = (ip[0] & 0x0F) * 4
    assert ip[0] >> 4 == 4 and ihl >= 20
    size = int.from_bytes(ip[2:4], "big")
    packet = ip[:size]
    assert size == len(packet)
    assert _sum16(packet[:ihl]) == 0
    assert packet[9] == 17
    udp = packet[ihl:]
    assert len(udp) >= 8
    assert int.from_bytes(udp[4:6], "big") == len(udp)
    pseudo = packet[12:20] + struct.pack("!BBH", 0, 17, len(udp))
    assert _sum16(pseudo + udp) == 0
    return {
        "vlan": vlan,
        "ttl": packet[8],
        "src": socket.inet_ntoa(packet[12:16]),
        "dst": socket.inet_ntoa(packet[16:20]),
        "sport": int.from_bytes(udp[:2], "big"),
        "dport": int.from_bytes(udp[2:4], "big"),
    }


@pytest.mark.parametrize("vlan", [10, 20])
@pytest.mark.parametrize("reply", [False, True])
def test_pat_pair_has_expected_tag_ttl_checksums_and_reversal(vlan, reply):
    public_port = PUBLIC_PORTS[vlan]
    lan = _decode(vrf_pat_peer.frame(vlan, reply, public_port, routed=reply))
    wan = _decode(vrf_pat_peer.frame(vlan, reply, public_port, routed=not reply))

    assert lan["vlan"] == vlan
    assert lan["ttl"] == (63 if reply else 64)
    assert wan["vlan"] is None
    assert wan["ttl"] == (64 if reply else 63)

    if not reply:
        assert (lan["src"], lan["sport"], lan["dst"], lan["dport"]) == (
            CLIENT,
            CLIENT_PORT,
            REMOTE,
            REMOTE_PORT,
        )
        assert (wan["src"], wan["sport"], wan["dst"], wan["dport"]) == (
            PUBLIC,
            public_port,
            REMOTE,
            REMOTE_PORT,
        )
    else:
        assert (lan["src"], lan["sport"], lan["dst"], lan["dport"]) == (
            REMOTE,
            REMOTE_PORT,
            CLIENT,
            CLIENT_PORT,
        )
        assert (wan["src"], wan["sport"], wan["dst"], wan["dport"]) == (
            REMOTE,
            REMOTE_PORT,
            PUBLIC,
            public_port,
        )


def test_digest_distinguishes_vlan_bound_public_port_and_transit_side():
    lan = vrf_pat_peer.frame(10, True, PUBLIC_PORTS[10], routed=True)
    other = vrf_pat_peer.frame(20, True, PUBLIC_PORTS[20], routed=True)
    altered = lan[:12] + other[12:16] + lan[16:]
    assert vrf_pat_peer.digest(0, lan) != vrf_pat_peer.digest(0, altered)
    assert lan[:6] != other[:6]
    first = vrf_pat_peer.frame(10, False, PUBLIC_PORTS[10], routed=True)
    crossed = vrf_pat_peer.frame(10, False, PUBLIC_PORTS[20], routed=True)
    assert vrf_pat_peer.digest(1, first) != vrf_pat_peer.digest(1, crossed)
    for link, packet in ((0, first), (1, lan), (1, first[:-1]), (0, lan[:-1] + b"x")):
        with pytest.raises(ValueError):
            vrf_pat_peer.digest(link, packet)
