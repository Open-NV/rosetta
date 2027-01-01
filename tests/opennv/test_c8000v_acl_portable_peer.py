"""Offline wire and receive checks for deterministic portable C8000V ACL probes."""

import socket
import struct

from lab.c8000v import acl_portable_peer as peer


def independent_checksum(data):
    if len(data) & 1:
        data += b"\x00"
    total = sum(int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def test_phase_and_case_contract():
    assert peer.PHASES == ("unbound", "attached", "detached", "reapplied")
    assert peer.CASES == (
        "udp-5299",
        "udp-5300",
        "udp-5305",
        "udp-5310",
        "udp-5311",
        "tcp-443",
        "tcp-444",
        "wrong-source",
        "wrong-destination",
        "reverse",
    )
    assert len(peer.CASES) * 2 == 20


def test_probe_addresses_header_and_transport_checksums():
    expected = {
        "ipv4": ("192.0.2.53", "198.51.100.10"),
        "ipv6": ("2001:db8:1::53", "2001:db8:2::10"),
    }
    for family, (src_text, dst_text) in expected.items():
        version = 4 if family == "ipv4" else 6
        src_expected = socket.inet_pton(
            socket.AF_INET if version == 4 else socket.AF_INET6, src_text
        )
        dst_expected = socket.inet_pton(
            socket.AF_INET if version == 4 else socket.AF_INET6, dst_text
        )
        for case in peer.CASES:
            packets = []
            for attempt in range(3):
                raw = peer.probe("attached", family, case, attempt)
                packets.append(raw)
                src_port = 0 if family == "ipv4" else 1
                if case == "reverse":
                    src_port = 1 - src_port
                dst_port = src_port
                assert raw[6:12] == peer.MAC[src_port]
                assert raw[:6] == peer.ROUTER_MAC[dst_port]
                assert raw[12:14] == (b"\x08\x00" if version == 4 else b"\x86\xdd")
                ip = raw[14:]
                if version == 4:
                    assert ip[0] == 0x45 and ip[8] == 64
                    assert independent_checksum(ip[:20]) == 0
                    src, dst, segment, proto = ip[12:16], ip[16:20], ip[20:], ip[9]
                else:
                    assert ip[0] >> 4 == 6 and ip[7] == 64
                    src, dst, segment, proto = ip[8:24], ip[24:40], ip[40:], ip[6]
                if case == "reverse":
                    assert (src, dst) == (dst_expected, src_expected)
                elif case == "wrong-source":
                    assert src not in (src_expected, dst_expected)
                elif case == "wrong-destination":
                    assert dst not in (src_expected, dst_expected)
                else:
                    assert (src, dst) == (src_expected, dst_expected)
                pseudo = (
                    src
                    + dst
                    + (
                        struct.pack("!I3xB", len(segment), proto)
                        if version == 6
                        else struct.pack("!BBH", 0, proto, len(segment))
                    )
                )
                assert independent_checksum(pseudo + segment) == 0
            assert len(set(packets)) == 3


def _routed_frame(family, case, attempt, phase):
    raw = peer.probe(phase, family, case, attempt)
    ip = bytearray(raw[14:])
    if family == "ipv4":
        ip[8] = 63
        ip[10:12] = b"\0\0"
        ip[10:12] = struct.pack("!H", independent_checksum(ip[:20]))
        egress = 1 if case != "reverse" else 0
    else:
        ip[7] = 63
        egress = 0 if case != "reverse" else 1
    return peer.ethernet(peer.MAC[egress], peer.ROUTER_MAC[egress], bytes(ip), raw[12:14]), egress


def test_forwarded_matches_exact_phase_family_case_and_attempt():
    for family in ("ipv4", "ipv6"):
        for case in peer.CASES:
            raw, egress = _routed_frame(family, case, 2, "attached")
            assert peer.forwarded(egress, raw, "attached", family, case, 2)
            assert not peer.forwarded(egress, raw, "detached", family, case, 2)
            assert not peer.forwarded(egress, raw, "attached", family, case, 1)
            assert not peer.forwarded(1 - egress, raw, "attached", family, case, 2)


def test_endpoint_records_only_sent_matching_forward_and_detects_duplicates():
    endpoint = peer.Endpoints.__new__(peer.Endpoints)
    endpoint.sent, endpoint.received = set(), set()
    endpoint.counts, endpoint.duplicates = [0] * 20, False
    family, case, attempt, phase = "ipv4", "udp-5305", 1, "unbound"
    frame, egress = _routed_frame(family, case, attempt, phase)
    endpoint.record(egress, frame, phase)
    assert endpoint.counts == [0] * 20
    endpoint.sent.add((family, case, attempt))
    endpoint.record(egress, frame, phase)
    assert endpoint.counts[2] == 1
    endpoint.record(egress, frame, phase)
    assert endpoint.counts[2] == 1
    assert endpoint.duplicates
