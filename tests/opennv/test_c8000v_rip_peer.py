"""Offline packet and accounting checks for the isolated C8000V RIP peer."""

import importlib.util
import struct
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2] / "lab/c8000v/rip_peer.py"
SPEC = importlib.util.spec_from_file_location("c8000v_rip_peer_under_test", PATH)
peer = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(peer)


def checksum(data):
    """Independent one's-complement checksum implementation for test packets."""
    if len(data) % 2:
        data += b"\x00"
    total = sum(int.from_bytes(data[index : index + 2], "big") for index in range(0, len(data), 2))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def ipv4_udp(src, dst, payload, *, sport=520, dport=520, ttl=1, ident=0, udp_checksum=True):
    udp = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload
    if udp_checksum:
        pseudo = src + dst + struct.pack("!BBH", 0, 17, len(udp))
        udp = udp[:6] + struct.pack("!H", checksum(pseudo + udp) or 0xFFFF) + udp[8:]
    header = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), ident, 0, ttl, 17, 0, src, dst)
    header = header[:10] + struct.pack("!H", checksum(header)) + header[12:]
    return header + udp


def eth(dst, src, payload, ethertype=b"\x08\x00"):
    return dst + src + ethertype + payload


def rip_export_payload(metric=1):
    return bytes.fromhex("02020000") + struct.pack(
        "!HH4s4s4sI", 2, 0, bytes((203, 0, 113, 0)), peer.MASK, peer.ZERO, metric
    )


def router_export_frame(*, src_mac=None, dst_mac=None, src_ip=None, dst_ip=None, ttl=1, metric=1):
    return eth(
        dst_mac or peer.MULTICAST,
        src_mac or bytes.fromhex("02000000f001"),
        ipv4_udp(
            src_ip or peer.GATEWAY[peer.PARTNER],
            dst_ip or peer.GROUP,
            rip_export_payload(metric),
            ttl=ttl,
        ),
    )


def router_arp_frame(
    port,
    *,
    operation=2,
    dst_mac=None,
    sender_mac=None,
    target_mac=None,
    sender_ip=None,
    target_ip=None,
):
    router_mac = sender_mac or bytes.fromhex("02000000f0" + f"{port + 1:02x}")
    ethernet_dst = dst_mac or peer.MAC[port]
    arp_target_mac = (
        target_mac if target_mac is not None else (peer.MAC[port] if operation == 2 else bytes(6))
    )
    arp_target_ip = target_ip or peer.HOST[port]
    body = (
        peer.ARP
        + struct.pack("!H", operation)
        + router_mac
        + (sender_ip or peer.GATEWAY[port])
        + arp_target_mac
        + arp_target_ip
    )
    return (ethernet_dst + router_mac + body).ljust(60, b"\x00")


def sent_probe_ip(dst, serial, *, ttl=64):
    """Construct the probe independently from the worker implementation."""
    icmp = struct.pack("!BBHHH", 8, 0, 0, 0x524F, serial) + b"OpenNV-Rosetta-RIP-probe"
    icmp = icmp[:2] + struct.pack("!H", checksum(icmp)) + icmp[4:]
    src = bytes((203, 0, 113, 2))
    header = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(icmp), serial, 0, ttl, 1, 0, src, dst)
    header = header[:10] + struct.pack("!H", checksum(header)) + header[12:]
    return header + icmp


def forwarded_echo_frame(dst, serial, *, ttl=63, checksum_delta=0, dst_mac=None, src_mac=None):
    packet = bytearray(sent_probe_ip(dst, serial, ttl=ttl))
    packet[10:12] = b"\x00\x00"
    packet[10:12] = struct.pack("!H", (checksum(packet[:20]) + checksum_delta) & 0xFFFF)
    return eth(
        dst_mac or peer.MAC[peer.PARTNER], src_mac or bytes.fromhex("02000000f001"), bytes(packet)
    )


def endpoint_with_pending(dst, serial):
    endpoint = peer.Endpoints.__new__(peer.Endpoints)
    endpoint.routers = [bytes.fromhex("02000000f001"), bytes.fromhex("02000000f002")]
    endpoint.pending = {sent_probe_ip(dst, serial, ttl=63): (peer.counters(), "permit")}
    endpoint.senders = [None, None]
    return endpoint


def valid_report():
    report = {}
    for phase, (rounds, metric) in peer.PLAN.items():
        row = peer.counters()
        row["sent"] = rounds
        row["updates"] = 0 if metric is None else (rounds + 2) // 3
        row["connected"] = rounds
        row["permit"] = rounds if phase in {"learn", "relearn"} else 0
        row["exports"] = 1 if phase == "learn" else 0
        report[phase] = row
    return report


def test_probe_and_rip_update_bytes_match_independent_vectors():
    probe = peer.probe(peer.DEST["permit"], 0x1234)
    assert probe.hex() == (
        "450000341234000040010256cb007102c6336409"
        "0800a0c4524f12344f70656e4e562d526f73657474612d5249502d70726f6265"
    )
    assert checksum(probe[:20]) == 0
    assert checksum(probe[20:]) == 0

    update = peer.rip_update(1)
    assert update.hex() == (
        "01005e000009020000009001080045000048000000000111179bc0000201e0000009"
        "020802080034641a0202000000020000c6120500ffffff000000000000000001"
        "00020000c6336400ffffff000000000000000001"
    )
    ip = update[14:]
    udp = ip[20:]
    pseudo = ip[12:20] + struct.pack("!BBH", 0, 17, len(udp))
    assert checksum(ip[:20]) == 0
    assert checksum(pseudo + udp) == 0


def test_arp_frame_and_router_arp_acceptance_are_interface_scoped():
    request = peer.arp_frame(peer.PARTNER)
    assert request.hex() == (
        "ffffffffffff02000000900108060001080006040001020000009001c0000201"
        "000000000000c0000202000000000000000000000000000000000000"
    )
    assert len(request) == 60

    query = router_arp_frame(peer.PARTNER, operation=1, dst_mac=b"\xff" * 6)
    answer = router_arp_frame(peer.PARTNER)
    assert peer.arp_from_router(peer.PARTNER, query) == "query"
    assert peer.arp_from_router(peer.PARTNER, answer) == "answer"
    assert peer.arp_from_router(peer.LAN, query) is None
    assert peer.arp_from_router(peer.PARTNER, router_arp_frame(peer.PARTNER, operation=3)) is None
    assert (
        peer.arp_from_router(
            peer.PARTNER, router_arp_frame(peer.PARTNER, sender_ip=peer.HOST[peer.PARTNER])
        )
        is None
    )
    assert (
        peer.arp_from_router(
            peer.PARTNER, router_arp_frame(peer.PARTNER, target_ip=peer.GATEWAY[peer.PARTNER])
        )
        is None
    )
    assert (
        peer.arp_from_router(
            peer.PARTNER, router_arp_frame(peer.PARTNER, sender_mac=peer.MAC[peer.PARTNER])
        )
        is None
    )
    assert (
        peer.arp_from_router(
            peer.PARTNER, router_arp_frame(peer.PARTNER, sender_mac=bytes.fromhex("01000000f001"))
        )
        is None
    )
    assert (
        peer.arp_from_router(
            peer.PARTNER, router_arp_frame(peer.PARTNER, dst_mac=bytes.fromhex("02000000ffff"))
        )
        is None
    )
    wrong_target_hardware = bytearray(answer)
    wrong_target_hardware[32:38] = bytes.fromhex("02000000ffff")
    assert peer.arp_from_router(peer.PARTNER, bytes(wrong_target_hardware)) is None


def test_rip_event_accepts_exact_export_and_marks_wrong_link_passive():
    frame = router_export_frame()
    assert peer.rip_event(peer.PARTNER, frame) == "exports"
    assert peer.rip_event(peer.LAN, frame) == "passive_udp520"


def test_rip_event_classifies_the_exact_ripv2_request_separately():
    request = bytes.fromhex("01020000") + bytes(19) + b"\x10"
    frame = eth(
        peer.MULTICAST,
        bytes.fromhex("02000000f001"),
        ipv4_udp(peer.GATEWAY[peer.PARTNER], peer.GROUP, request),
    )
    assert peer.rip_event(peer.PARTNER, frame) == "requests"


@pytest.mark.parametrize(
    "frame",
    [
        router_export_frame(src_ip=peer.HOST[peer.PARTNER]),
        router_export_frame(dst_ip=peer.HOST[peer.PARTNER]),
        router_export_frame(dst_mac=peer.MAC[peer.PARTNER]),
        router_export_frame(ttl=0),
        router_export_frame(metric=2),
    ],
)
def test_rip_event_rejects_wrong_export_identity_or_content(frame):
    assert peer.rip_event(peer.PARTNER, frame) == "unexpected_udp520"


def test_rip_event_rejects_reversed_ports_fragment_and_bad_checksums():
    payload = rip_export_payload()
    src = peer.GATEWAY[peer.PARTNER]
    dst = peer.GROUP
    reverse = eth(
        peer.MULTICAST,
        bytes.fromhex("02000000f001"),
        ipv4_udp(src, dst, payload, sport=521, dport=520),
    )
    assert peer.rip_event(peer.PARTNER, reverse) == "unexpected_udp520"

    fragmented = bytearray(router_export_frame())
    fragmented[20:22] = struct.pack("!H", 0x2000)
    fragmented[24:26] = struct.pack("!H", checksum(fragmented[14:34]))
    assert peer.rip_event(peer.PARTNER, bytes(fragmented)) == "unexpected_udp520"

    bad_ip_checksum = bytearray(router_export_frame())
    bad_ip_checksum[24] ^= 1
    assert peer.rip_event(peer.PARTNER, bytes(bad_ip_checksum)) == "unexpected_udp520"

    bad_udp_checksum = bytearray(router_export_frame())
    bad_udp_checksum[-1] ^= 1
    assert peer.rip_event(peer.PARTNER, bytes(bad_udp_checksum)) == "unexpected_udp520"


def test_rip_event_ignores_non_udp520_and_non_ipv4_frames():
    payload = rip_export_payload()
    ip_packet = ipv4_udp(peer.GATEWAY[peer.PARTNER], peer.GROUP, payload, dport=521)
    assert (
        peer.rip_event(peer.PARTNER, eth(peer.MULTICAST, bytes.fromhex("02000000f001"), ip_packet))
        is None
    )
    assert (
        peer.rip_event(
            peer.PARTNER, eth(peer.MULTICAST, bytes.fromhex("02000000f001"), b"x" * 30, b"\x86\xdd")
        )
        is None
    )


def test_forwarded_probe_attribution_is_exact_interface_and_one_shot():
    dst = peer.DEST["permit"]
    serial = 77
    endpoint = endpoint_with_pending(dst, serial)
    frame = forwarded_echo_frame(dst, serial)
    stats = endpoint.pending[sent_probe_ip(dst, serial, ttl=63)][0]
    endpoint.ingest(peer.PARTNER, frame, stats)
    assert endpoint.pending == {}
    assert stats["permit"] == 1
    with pytest.raises(ValueError, match="unmatched forwarded echo request"):
        endpoint.ingest(peer.PARTNER, frame, stats)


@pytest.mark.parametrize(
    "frame,port",
    [
        (forwarded_echo_frame(peer.DEST["permit"], 77, ttl=62), peer.PARTNER),
        (forwarded_echo_frame(peer.DEST["permit"], 77, checksum_delta=1), peer.PARTNER),
        (
            forwarded_echo_frame(peer.DEST["permit"], 77, src_mac=bytes.fromhex("02000000ffff")),
            peer.PARTNER,
        ),
        (
            forwarded_echo_frame(peer.DEST["permit"], 77, dst_mac=bytes.fromhex("02000000ffff")),
            peer.PARTNER,
        ),
    ],
)
def test_forwarded_probe_attribution_rejects_wrong_interface_packet_or_ttl(frame, port):
    endpoint = endpoint_with_pending(peer.DEST["permit"], 77)
    with pytest.raises(ValueError, match="unmatched forwarded echo request"):
        endpoint.ingest(port, frame, peer.counters())


def test_forwarded_probe_on_wrong_interface_is_not_credited():
    endpoint = endpoint_with_pending(peer.DEST["permit"], 77)
    stats = endpoint.pending[sent_probe_ip(peer.DEST["permit"], 77, ttl=63)][0]
    frame = forwarded_echo_frame(peer.DEST["permit"], 77)
    endpoint.ingest(peer.LAN, frame, stats)
    assert stats["permit"] == 0
    assert len(endpoint.pending) == 1


def test_ingest_rejects_rip_frame_from_unlearned_mac():
    endpoint = endpoint_with_pending(peer.DEST["permit"], 77)
    endpoint.routers[peer.PARTNER] = bytes.fromhex("02000000f099")
    with pytest.raises(ValueError, match="unrecognized RIP sender"):
        endpoint.ingest(peer.PARTNER, router_export_frame(), peer.counters())


def test_report_accepts_expected_sequence_and_threshold_boundary():
    report = valid_report()
    report["learn"]["connected"] = (peer.PLAN["learn"][0] * 3 + 3) // 4
    report["learn"]["permit"] = peer.PLAN["learn"][0] // 2
    assert peer.verify(report) is None


@pytest.mark.parametrize(
    "mutate",
    [
        lambda report: report.pop("learn"),
        lambda report: report.update(extra=peer.counters()),
        lambda report: report["learn"].update(sent=49),
        lambda report: report["learn"].update(updates=1),
        lambda report: report["learn"].update(connected=37),
        lambda report: report["relearn"].update(connected=22),
        lambda report: report["learn"].update(permit=24),
        lambda report: report["learn"].update(deny=1),
        lambda report: report["learn"].update(exports=0),
        lambda report: report["learn"].update(passive_udp520=1),
        lambda report: report["baseline"].update(permit=1),
        lambda report: report["learn"].update(sent=True),
        lambda report: report["learn"].update(sent=4097),
    ],
)
def test_report_rejects_incomplete_or_failed_observations(mutate):
    report = valid_report()
    mutate(report)
    with pytest.raises(ValueError):
        peer.verify(report)


def test_report_rejects_reordered_phases():
    report = valid_report()
    reversed_report = dict(reversed(list(report.items())))
    with pytest.raises(ValueError, match="incomplete sequence"):
        peer.verify(reversed_report)
