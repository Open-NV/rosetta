"""Offline coverage for the synthetic Ethernet BFD path helpers."""

import struct

import pytest

from lab.c8000v.bfd_path import (
    BACKUP,
    BMAC,
    DEST,
    DISC,
    IPV4,
    PLAN,
    TALLIES,
    Relay,
    backup_arp,
    backup_event,
    control_payload,
    echo,
    verify,
)
from lab.c8000v.bfd_wire import BFDState, ControlPacket
from lab.c8000v.rip_peer import GATEWAY, HOST, LAN, MAC, PARTNER, checksum, datagram
from lab.c8000v.rip_peer import IPV4 as RIP_IPV4

ROUTER = bytes.fromhex("02000000aa01")
LAN_ROUTER = bytes.fromhex("02000000aa02")


class FakeLink:
    def __init__(self):
        self.frames = []

    def send(self, frame):
        self.frames.append(frame)
        return len(frame)


def relay_with_fake_links():
    relay = Relay.__new__(Relay)
    relay.routers = [ROUTER, LAN_ROUTER]
    relay.alternate = None
    relay.pending = {}
    relay.pending_replies = {}
    relay.senders = [FakeLink(), FakeLink()]
    return relay


def _rechecksum_ip(frame):
    ip = bytearray(frame[14:])
    ip[10:12] = b"\x00\x00"
    ip[10:12] = struct.pack("!H", checksum(bytes(ip[:20])))
    return frame[:14] + bytes(ip)


def _valid_report():
    report = {}
    for name, (rounds, transmitting, stable) in PLAN.items():
        row = dict.fromkeys(TALLIES, 0)
        row["sent"] = rounds
        row["connected"] = row["connected_return"] = rounds
        row["alternate"] = row["alternate_return"] = rounds
        if transmitting:
            row["tx"] = 4
            row["poll"] = row["final"] = 1
            row["up"] = 1
        if stable == "up":
            row["up"] = rounds
            row["single"] = row["single_return"] = rounds
            row["primary"] = row["primary_return"] = rounds
        if stable == "down":
            row["down"] = 1
            row["backup"] = row["backup_return"] = rounds
        if name == "interrupt":
            row["down"] = 2
        report[name] = row
    return report


def _forwarded_frame(destination, serial, mac):
    return mac + ROUTER + IPV4 + echo(destination, serial, ttl=63)


def _router_control_frame(payload):
    udp = struct.pack("!HHHH", 53001, 3784, 8 + len(payload), 0) + payload
    pseudo = GATEWAY[PARTNER] + HOST[PARTNER] + struct.pack("!HH", 17, len(udp))
    udp = udp[:6] + struct.pack("!H", checksum(pseudo + udp) or 0xFFFF) + udp[8:]
    return (
        MAC[PARTNER]
        + ROUTER
        + RIP_IPV4
        + datagram(GATEWAY[PARTNER], HOST[PARTNER], 17, udp, 255, 0x1020)
    )


def _backup_query(router_mac):
    return (
        b"\xff" * 6
        + router_mac
        + b"\x08\x06"
        + struct.pack("!HHBBH", 1, 0x0800, 6, 4, 1)
        + router_mac
        + GATEWAY[PARTNER]
        + bytes(6)
        + BACKUP
    ).ljust(60, b"\x00")


def _backup_answer(router_mac):
    return (
        BMAC
        + router_mac
        + b"\x08\x06"
        + struct.pack("!HHBBH", 1, 0x0800, 6, 4, 2)
        + router_mac
        + GATEWAY[PARTNER]
        + BMAC
        + BACKUP
    ).ljust(60, b"\x00")


def test_control_payload_decodes_synthetic_router_unicast_bfd():
    packet = ControlPacket(
        state=BFDState.INIT,
        my_discriminator=0x10203040,
        your_discriminator=DISC,
        detect_mult=5,
    )
    frame = _router_control_frame(packet.encode())
    assert control_payload(frame, ROUTER) == packet.encode()


@pytest.mark.parametrize("field", ["ttl", "ip_checksum", "udp_checksum", "source", "destination"])
def test_control_payload_rejects_invalid_envelope_fields(field):
    frame = bytearray(_router_control_frame(ControlPacket(my_discriminator=10).encode()))
    ip = 14
    if field == "ttl":
        frame[ip + 8] = 254
        frame = bytearray(_rechecksum_ip(bytes(frame)))
    elif field == "ip_checksum":
        frame[ip + 10] ^= 0x01
    elif field == "udp_checksum":
        frame[ip + 20 + 6] ^= 0x01
    elif field == "source":
        frame[ip + 12 : ip + 16] = HOST[1]
        frame = bytearray(_rechecksum_ip(bytes(frame)))
    else:
        frame[ip + 16 : ip + 20] = HOST[1]
        frame = bytearray(_rechecksum_ip(bytes(frame)))
    with pytest.raises(ValueError, match="control-envelope"):
        control_payload(bytes(frame), ROUTER)


def test_control_payload_ignores_other_unicast_udp_destination_port():
    frame = bytearray(_router_control_frame(ControlPacket(my_discriminator=10).encode()))
    frame[14 + 20 + 2 : 14 + 20 + 4] = struct.pack("!H", 3785)
    assert control_payload(bytes(frame), ROUTER) is None


def test_backup_arp_query_and_reply_are_classified_and_learned():
    query = _backup_query(ROUTER)
    assert backup_event(query) == "query"
    relay = relay_with_fake_links()
    row = dict.fromkeys(TALLIES, 0)
    relay.ingest(PARTNER, query, row)
    assert relay.senders[PARTNER].frames == [backup_arp(ROUTER)]

    answer = _backup_answer(ROUTER)
    assert backup_event(answer) == "answer"
    relay.ingest(PARTNER, answer, row)
    assert relay.alternate == ROUTER
    assert backup_event(_backup_answer(ROUTER)) == "answer"


def test_backup_arp_rejects_mismatched_sender_hardware_address():
    frame = bytearray(_backup_query(ROUTER))
    frame[22] ^= 1
    assert backup_event(bytes(frame)) is None


def test_phase_verifier_accepts_full_synthetic_primary_and_backup_series():
    verify(_valid_report())


@pytest.mark.parametrize(
    ("phase", "field", "value", "message"),
    [
        ("active", "primary_return", 0, "missing-primary-path"),
        ("baseline", "backup_return", 0, "missing-backup-or-withdrawal"),
        ("negotiate", "final", 0, "inconsistent-path-counts"),
        ("interrupt", "tx", 1, "inconsistent-path-counts"),
        ("withdrawn", "up", 1, "missing-backup-or-withdrawal"),
    ],
)
def test_phase_verifier_rejects_bad_phase_counts(phase, field, value, message):
    report = _valid_report()
    report[phase][field] = value
    with pytest.raises(ValueError, match=message):
        verify(report)


def test_phase_verifier_requires_router_down_and_exact_phase_order():
    report = _valid_report()
    report["interrupt"]["down"] = 0
    report["withdrawn"]["down"] = 0
    with pytest.raises(ValueError, match="missing-router-down"):
        verify(report)
    report = _valid_report()
    with pytest.raises(ValueError, match="incomplete-path-series"):
        verify({name: report[name] for name in reversed(report)})


@pytest.mark.parametrize("path_mac,expected", [(MAC[PARTNER], "primary"), (BMAC, "backup")])
def test_forwarded_floating_request_and_matching_return_on_each_path(path_mac, expected):
    relay = relay_with_fake_links()
    row = dict.fromkeys(TALLIES, 0)
    destination = DEST["floating"]
    serial = 0x1234
    request_ip = echo(destination, serial, ttl=63)
    relay.pending[request_ip] = (row, "floating", serial)

    relay.ingest(PARTNER, _forwarded_frame(destination, serial, path_mac), row)

    assert row[expected] == 1
    assert row[expected + "_return"] == 0
    assert len(relay.senders[PARTNER].frames) == 1
    outgoing = relay.senders[PARTNER].frames[0]
    assert outgoing[:6] == ROUTER
    assert outgoing[6:12] == path_mac
    reply_ip = echo(destination, serial, reply=True, ttl=63)
    assert reply_ip in relay.pending_replies

    relay.ingest(LAN, MAC[LAN] + LAN_ROUTER + IPV4 + reply_ip, row)
    assert row[expected + "_return"] == 1


def test_forwarding_return_mismatch_is_rejected_on_both_paths():
    relay = relay_with_fake_links()
    row = dict.fromkeys(TALLIES, 0)
    destination = DEST["floating"]
    serial = 9
    relay.pending[echo(destination, serial, ttl=63)] = (row, "floating", serial)
    relay.ingest(PARTNER, _forwarded_frame(destination, serial, MAC[PARTNER]), row)
    with pytest.raises(ValueError, match="unexpected-return"):
        relay.ingest(
            LAN, MAC[LAN] + LAN_ROUTER + IPV4 + echo(destination, serial, reply=True, ttl=64), row
        )
