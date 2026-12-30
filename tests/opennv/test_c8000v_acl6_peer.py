"""Offline wire checks for the deterministic C8000V IPv6 ACL peer."""

import struct

from lab.c8000v import acl6_peer as peer


def independent_checksum(data):
    if len(data) % 2:
        data += b"\x00"
    total = sum(int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def frame(
    port,
    attempt,
    dport,
    *,
    phase="inbound",
    ttl=63,
    src=None,
    dst=None,
    macsrc=None,
    macdst=None,
    marker=None,
    bad_udp=False,
):
    src = peer.HOST[peer.PARTNER] if src is None else src
    dst = peer.HOST[peer.LAN] if dst is None else dst
    content = f"OpenNV-acl6-{phase}-{attempt:02d}-{dport}".encode() if marker is None else marker
    udp = struct.pack("!HHHH", 40000 + attempt, dport, 8 + len(content), 0) + content
    pseudo = src + dst + struct.pack("!I3xB", len(udp), 17)
    udp = udp[:6] + struct.pack("!H", independent_checksum(pseudo + udp) or 0xFFFF) + udp[8:]
    if bad_udp:
        udp = udp[:6] + bytes(2) + udp[8:]
    ip = struct.pack("!IHBB16s16s", 6 << 28, len(udp), 17, ttl, src, dst) + udp
    return peer.ethernet(
        peer.MAC[peer.LAN] if macdst is None else macdst,
        peer.ROUTER_MAC[peer.LAN] if macsrc is None else macsrc,
        ip,
    )


def router_solicitation(port, *, target=None, sender=None):
    target = peer.HOST[port] if target is None else target
    sender = peer.GATEWAY[port] if sender is None else sender
    dst = bytes.fromhex("ff0200000000000000000001ff") + target[-3:]
    body = struct.pack("!BBHI16s", 135, 0, 0, 0, target) + b"\x01\x01" + peer.ROUTER_MAC[port]
    pseudo = sender + dst + struct.pack("!I3xB", len(body), 58)
    body = body[:2] + struct.pack("!H", independent_checksum(pseudo + body)) + body[4:]
    ip = struct.pack("!IHBB16s16s", 6 << 28, len(body), 58, 255, sender, dst) + body
    return peer.ethernet(bytes.fromhex("3333ff") + target[-3:], peer.ROUTER_MAC[port], ip)


def test_udp_probe_wire_format_and_forwarded_checks():
    packet = peer.udp_packet("inbound", 2, 5050)
    ip, udp = packet[:40], packet[40:]
    assert ip[6:8] == b"\x11@"
    assert independent_checksum(peer.pseudo(ip[8:24], ip[24:40], 17, len(udp)) + udp) == 0
    assert peer.forwarded(peer.LAN, frame(peer.LAN, 2, 5050), "inbound", 2) == 5050
    assert peer.forwarded(peer.PARTNER, frame(peer.LAN, 2, 5050), "inbound", 2) is None
    assert (
        peer.forwarded(peer.LAN, frame(peer.LAN, 2, 5050, phase="outbound"), "inbound", 2) is None
    )
    assert peer.forwarded(peer.LAN, frame(peer.LAN, 2, 5050, ttl=64), "inbound", 2) is None
    assert peer.forwarded(peer.LAN, frame(peer.LAN, 2, 5050, bad_udp=True), "inbound", 2) is None
    assert (
        peer.forwarded(peer.LAN, frame(peer.LAN, 2, 5050, src=peer.GATEWAY[0]), "inbound", 2)
        is None
    )
    assert (
        peer.forwarded(peer.LAN, frame(peer.LAN, 2, 5050, macsrc=peer.ROUTER_MAC[0]), "inbound", 2)
        is None
    )


def test_all_phases_and_ports_have_unique_exact_markers():
    for phase in peer.PHASES:
        for attempt in range(1, 4):
            for port in peer.PORTS:
                assert (
                    peer.forwarded(
                        peer.LAN, frame(peer.LAN, attempt, port, phase=phase), phase, attempt
                    )
                    == port
                )
                assert (
                    peer.forwarded(
                        peer.LAN,
                        frame(peer.LAN, attempt, port, phase=phase),
                        "restored" if phase != "restored" else "unbound",
                        attempt,
                    )
                    is None
                )


def test_neighbor_discovery_acceptance_and_reply_checksum():
    request = router_solicitation(peer.PARTNER)
    reply = peer.neighbor_advertisement(peer.PARTNER, request)
    assert reply is not None
    body = reply[54:]
    assert body[:2] == b"\x88\x00"
    pseudo = reply[22:38] + reply[38:54] + struct.pack("!I3xB", len(body), 58)
    assert independent_checksum(pseudo + body) == 0
    assert reply[:12] == peer.ROUTER_MAC[peer.PARTNER] + peer.MAC[peer.PARTNER]
    assert peer.neighbor_advertisement(peer.LAN, request) is None
    altered = bytearray(request)
    altered[-1] ^= 1
    assert peer.neighbor_advertisement(peer.PARTNER, bytes(altered)) is None
    assert (
        peer.neighbor_advertisement(
            peer.PARTNER, router_solicitation(peer.PARTNER, target=peer.GATEWAY[0])
        )
        is None
    )
    assert (
        peer.neighbor_advertisement(
            peer.PARTNER, router_solicitation(peer.PARTNER, sender=peer.HOST[peer.PARTNER])
        )
        is None
    )


def test_short_stale_and_unexpected_frames_are_ignored():
    assert peer.forwarded(peer.LAN, b"\x00" * 13, "inbound", 1) is None
    assert peer.forwarded(peer.LAN, frame(peer.LAN, 1, 4999, marker=b"stale"), "inbound", 1) is None
    assert (
        peer.forwarded(peer.LAN, frame(peer.LAN, 1, 4999, macdst=b"\xff" * 6), "inbound", 1) is None
    )


def test_distinct_received_after_send_only_and_readiness_excluded():
    endpoint = peer.Endpoints.__new__(peer.Endpoints)
    endpoint.sent = set()
    endpoint.received = set()
    endpoint.counts = dict.fromkeys(peer.PORTS, 0)
    endpoint.duplicates = False
    for i in (0, 1, 2, 3):
        raw = frame(peer.LAN, i, 4999)
        endpoint.record(peer.LAN, raw, "inbound")
        assert endpoint.counts[4999] == max(0, i - 1)
        endpoint.sent.add(("inbound", i, 4999))
        endpoint.record(peer.LAN, raw, "inbound")
        assert endpoint.counts[4999] == i
        if i == 0:
            endpoint.record(peer.LAN, raw, "inbound")
        assert not endpoint.duplicates
    endpoint.record(peer.LAN, frame(peer.LAN, 1, 4999), "inbound")
    assert endpoint.duplicates
    assert endpoint.counts[4999] == 3
