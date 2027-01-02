"""Offline wire checks for the isolated IOS XE VRF idle peer."""

import socket
import struct

from lab.c8000v import edge_peer as edge
from lab.c8000v import vrf_idle_peer as peer

PHASES = ("open", "early", "stale-1", "resume")
CLIENT, REMOTE, PUBLIC = "192.0.2.21", "198.51.100.10", "198.51.100.1"


def checksum(data):
    if len(data) & 1:
        data += b"\0"
    total = sum(int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def test_vlan_phase_frames_have_exact_wire_headers_and_independent_checksums():
    for vlan in (10, 20):
        for reply in (False, True):
            for routed in (False, True):
                packets = []
                payloads = []
                for phase in PHASES:
                    raw = peer.frame(vlan, reply, 45100, phase, routed=routed)
                    packets.append(raw)
                    on_lan = reply == routed
                    if on_lan:
                        router, host = edge.ROUTER_MAC[peer.LAN], peer.MAC[vlan]
                        assert raw[:12] == (host + router if reply else router + host)
                        assert raw[12:16] == struct.pack("!HH", 0x8100, vlan)
                        offset = 18
                    else:
                        remote = edge.HOST_MAC[REMOTE]
                        router = edge.ROUTER_MAC[peer.WAN]
                        assert raw[:12] == (router + remote if reply else remote + router)
                        assert raw[12:14] == b"\x08\x00"
                        offset = 14
                    assert raw[offset - 2 : offset] == b"\x08\x00"
                    ip = raw[offset:]
                    assert ip[0] == 0x45 and ip[8] == (63 if routed else 64) and ip[9] == 17
                    size = int.from_bytes(ip[2:4], "big")
                    packet = ip[:size]
                    assert checksum(packet[:20]) == 0
                    src, dst = socket.inet_ntoa(packet[12:16]), socket.inet_ntoa(packet[16:20])
                    assert (src, dst) == (
                        (REMOTE, CLIENT if routed else PUBLIC)
                        if reply
                        else (PUBLIC if routed else CLIENT, REMOTE)
                    )
                    udp = packet[20:]
                    client_port = 45000 if on_lan else 45100
                    assert struct.unpack("!HH", udp[:4]) == (
                        (9500, client_port) if reply else (client_port, 9500)
                    )
                    assert int.from_bytes(udp[4:6], "big") == len(udp)
                    pseudo = packet[12:20] + struct.pack("!BBH", 0, 17, len(udp))
                    assert checksum(pseudo + udp) == 0
                    payload = udp[8:]
                    assert payload.startswith(edge.MARKER + b"vrf-")
                    assert phase.encode("ascii") in payload
                    payloads.append(payload)
                assert len(set(packets)) == len(PHASES)
                assert len(set(payloads)) == len(PHASES)
