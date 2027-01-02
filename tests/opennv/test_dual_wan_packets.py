"""Offline wire checks for the isolated dual-WAN UDP peer."""

import socket
import struct

from lab.c8000v import dual_wan_peer as peer

PHASES = ("before", "failed", "restored")
CLIENT, SERVER = "192.0.2.21", "198.18.0.10"
PUBLIC = {0: "198.51.100.1", 2: "203.0.113.1"}
ROUTER_MAC = {
    0: bytes.fromhex("525400123456"),
    1: bytes.fromhex("525400123457"),
    2: bytes.fromhex("525400123458"),
}
PEER_MAC = {
    0: bytes.fromhex("020000000080"),
    1: bytes.fromhex("020000000021"),
    2: bytes.fromhex("020000000081"),
}


def checksum(data):
    if len(data) & 1:
        data += b"\0"
    total = sum(int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def test_dual_wan_udp_frames_have_exact_wire_headers_and_checksums():
    for wan in (0, 2):
        for session in range(3):
            client_port = 45000 + session
            public_port = 5100 + session
            for reply in (False, True):
                for routed in (False, True):
                    packets, payloads = [], []
                    for phase in PHASES:
                        raw = peer.frame(wan, session, phase, reply, public_port, routed=routed)
                        side = 1 if (reply == routed) else wan
                        destination_mac, source_mac = (
                            (PEER_MAC[side], ROUTER_MAC[side])
                            if routed
                            else (ROUTER_MAC[side], PEER_MAC[side])
                        )
                        assert raw[:12] == destination_mac + source_mac
                        assert raw[12:14] == b"\x08\x00"
                        ip = raw[14:]
                        assert ip[0] == 0x45 and ip[8] == (63 if routed else 64) and ip[9] == 17
                        size = int.from_bytes(ip[2:4], "big")
                        packet = ip[:size]
                        assert checksum(packet[:20]) == 0
                        src, dst = socket.inet_ntoa(packet[12:16]), socket.inet_ntoa(packet[16:20])
                        if not reply:
                            expected = (PUBLIC[wan], SERVER) if routed else (CLIENT, SERVER)
                            ports = (public_port, 9500) if routed else (client_port, 9500)
                        else:
                            expected = (SERVER, CLIENT) if routed else (SERVER, PUBLIC[wan])
                            ports = (9500, client_port) if routed else (9500, public_port)
                        assert (src, dst) == expected
                        udp = packet[20:]
                        assert struct.unpack("!HH", udp[:4]) == ports
                        assert int.from_bytes(udp[4:6], "big") == len(udp)
                        pseudo = packet[12:20] + struct.pack("!BBH", 0, 17, len(udp))
                        assert checksum(pseudo + udp) == 0
                        payload = udp[8:]
                        assert phase.encode("ascii") in payload
                        payloads.append(payload)
                        packets.append(raw)
                    assert len(set(packets)) == len(PHASES)
                    assert len(set(payloads)) == len(PHASES)
