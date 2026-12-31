"""Offline checks for the SONiC startup routing traffic frames."""

import socket
import struct

import pytest

from lab.sonic.rip.startup import traffic

STAGES = ("plain", "tagged", "withdrawn")
KINDS = ("route", "outside", "first", "second", "return")
DESTINATIONS = {
    "route": "198.51.100.129",
    "outside": "198.51.100.1",
    "first": "203.0.113.2",
    "second": "203.0.113.3",
    "return": "192.0.2.1",
}


def checksum(data):
    if len(data) % 2:
        data += b"\0"
    words = struct.unpack("!" + "H" * (len(data) // 2), data)
    total = sum(words)
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("kind", KINDS)
def test_datagram_has_valid_ipv4_udp_and_expected_endpoints(stage, kind):
    for index in range(8):
        for ttl in (64, 63):
            check_datagram(stage, kind, index, ttl)


def check_datagram(stage, kind, index, ttl):
    packet = traffic.datagram(stage, kind, index, ttl)
    assert isinstance(packet, bytes)
    assert len(packet) >= 29

    version_ihl = packet[0]
    assert version_ihl >> 4 == 4
    header_length = (version_ihl & 0x0F) * 4
    total_length = struct.unpack_from("!H", packet, 2)[0]
    assert header_length == 20
    assert total_length == len(packet)
    assert packet[8] == ttl
    assert packet[9] == socket.IPPROTO_UDP
    assert checksum(packet[:header_length]) == 0

    source = socket.inet_ntoa(packet[12:16])
    destination = socket.inet_ntoa(packet[16:20])
    expected_source = "203.0.113.2" if kind == "return" else "192.0.2.1"
    assert source == expected_source
    assert destination == DESTINATIONS[kind]

    udp = packet[header_length:]
    udp_length = struct.unpack_from("!H", udp, 4)[0]
    udp_checksum = struct.unpack_from("!H", udp, 6)[0]
    assert udp_length == len(udp)
    assert udp_checksum != 0
    pseudoheader = (
        packet[12:20] + b"\0" + bytes([socket.IPPROTO_UDP]) + struct.pack("!H", udp_length)
    )
    assert checksum(pseudoheader + udp) == 0


def test_datagram_marker_changes_with_stage_and_index():
    markers = {
        traffic.datagram(stage, "route", index, 64)[28:] for stage in STAGES for index in range(8)
    }
    assert len(markers) == len(STAGES) * 8
