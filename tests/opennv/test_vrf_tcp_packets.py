"""Wire-level checks for the VRF TCP peer's packet fixture."""

import socket
import struct

import pytest

from lab.c8000v import vrf_tcp_peer

CLIENT = "192.0.2.21"
REMOTE = "198.51.100.10"
PUBLICS = {10: "198.51.100.1", 20: "198.51.100.1", 30: "198.51.100.31", 40: "198.51.100.41"}
CLIENT_PORT = 45000
REMOTE_PORT = 443
CLIENT_STEPS = ("syn", "ack", "request", "final-ack", "fin", "close-ack")
SERVER_STEPS = ("syn-ack", "response", "fin-ack")
STEPS = CLIENT_STEPS + SERVER_STEPS


def _sum16(data):
    if len(data) % 2:
        data += b"\0"
    total = sum(struct.unpack("!" + "H" * (len(data) // 2), data))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def _decode(raw):
    assert len(raw) >= 14
    outer = int.from_bytes(raw[12:14], "big")
    if outer == 0x8100:
        assert len(raw) >= 18
        vlan = int.from_bytes(raw[14:16], "big") & 0x0FFF
        assert int.from_bytes(raw[16:18], "big") == 0x0800
        offset = 18
    else:
        vlan = None
        assert outer == 0x0800
        offset = 14

    packet = raw[offset:]
    assert len(packet) >= 40
    ihl = (packet[0] & 0x0F) * 4
    assert packet[0] >> 4 == 4 and ihl >= 20
    size = int.from_bytes(packet[2:4], "big")
    assert 40 <= size <= len(packet) and not any(packet[size:])
    packet = packet[:size]
    assert _sum16(packet[:ihl]) == 0
    assert packet[9] == 6
    tcp = packet[ihl:]
    assert len(tcp) >= 20
    tcp_len = len(tcp)
    pseudo = packet[12:20] + struct.pack("!BBH", 0, 6, tcp_len)
    assert _sum16(pseudo + tcp) == 0
    header_len = (tcp[12] >> 4) * 4
    assert 20 <= header_len <= tcp_len
    return {
        "vlan": vlan,
        "ttl": packet[8],
        "src": socket.inet_ntoa(packet[12:16]),
        "dst": socket.inet_ntoa(packet[16:20]),
        "sport": int.from_bytes(tcp[0:2], "big"),
        "dport": int.from_bytes(tcp[2:4], "big"),
        "seq": int.from_bytes(tcp[4:8], "big"),
        "ack": int.from_bytes(tcp[8:12], "big"),
        "flags": tcp[13],
        "payload": tcp[header_len:],
    }


@pytest.mark.parametrize("vlan", [10, 20, 30, 40])
@pytest.mark.parametrize("step", STEPS)
@pytest.mark.parametrize("routed", [False, True])
def test_tcp_frame_checksums_vlan_addresses_and_ports(vlan, step, routed):
    public_port = 40000 + vlan
    packet = _decode(vrf_tcp_peer.frame(vlan, step, public_port, routed=routed))
    from_server = step in SERVER_STEPS
    lan = (step in CLIENT_STEPS) != routed
    assert packet["vlan"] == (vlan if lan else None)
    assert packet["ttl"] == (63 if routed else 64)
    if from_server:
        expected = (
            REMOTE,
            REMOTE_PORT,
            CLIENT if routed else PUBLICS[vlan],
            CLIENT_PORT if routed else public_port,
        )
    else:
        expected = (
            CLIENT if not routed else PUBLICS[vlan],
            CLIENT_PORT if not routed else public_port,
            REMOTE,
            REMOTE_PORT,
        )
    assert (packet["src"], packet["sport"], packet["dst"], packet["dport"]) == expected


def test_tcp_exchange_sequence_flags_and_payload_integrity():
    packets = {
        step: _decode(vrf_tcp_peer.frame(10, step, 40010, routed=step in SERVER_STEPS))
        for step in STEPS
    }
    syn, syn_ack, ack = packets["syn"], packets["syn-ack"], packets["ack"]
    assert syn["flags"] == 0x02 and not syn["payload"]
    assert syn_ack["flags"] == 0x12 and not syn_ack["payload"]
    assert ack["flags"] == 0x10 and not ack["payload"]
    client_next = (syn["seq"] + 1) & 0xFFFFFFFF
    server_next = (syn_ack["seq"] + 1) & 0xFFFFFFFF
    assert syn_ack["ack"] == client_next
    assert (ack["seq"], ack["ack"]) == (client_next, server_next)

    request, response = packets["request"], packets["response"]
    assert request["flags"] == 0x18 and request["payload"]
    assert response["flags"] == 0x18 and response["payload"]
    assert (request["seq"], request["ack"]) == (client_next, server_next)
    server_after_response = (server_next + len(response["payload"])) & 0xFFFFFFFF
    client_after_request = (client_next + len(request["payload"])) & 0xFFFFFFFF
    assert (response["seq"], response["ack"]) == (server_next, client_after_request)
    final_ack = packets["final-ack"]
    assert final_ack["flags"] == 0x10 and not final_ack["payload"]
    assert (final_ack["seq"], final_ack["ack"]) == (client_after_request, server_after_response)

    fin, fin_ack, close_ack = packets["fin"], packets["fin-ack"], packets["close-ack"]
    assert fin["flags"] == fin_ack["flags"] == 0x11 and not fin["payload"]
    assert close_ack["flags"] == 0x10 and not close_ack["payload"]
    assert (fin["seq"], fin["ack"]) == (client_after_request, server_after_response)
    assert (fin_ack["seq"], fin_ack["ack"]) == (
        server_after_response,
        (client_after_request + 1) & 0xFFFFFFFF,
    )
    assert (close_ack["seq"], close_ack["ack"]) == (
        (client_after_request + 1) & 0xFFFFFFFF,
        (server_after_response + 1) & 0xFFFFFFFF,
    )
