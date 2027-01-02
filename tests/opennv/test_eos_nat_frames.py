"""Offline wire and replay checks for the EOS static NAT probe."""

import socket
import struct

import pytest

from lab.eos.link import nat_frames
from lab.eos.static_paths.traffic import checksum


def _valid_rows(phase):
    rows = []
    for attempt in range(3):
        for name, (ingress, original, changed) in nat_frames.FLOWS.items():
            endpoints = changed if phase in ("configured", name + "-only") and changed else original
            label, digest = nat_frames.classify(
                phase,
                name,
                attempt,
                3 - ingress,
                nat_frames.datagram(phase, name, attempt, endpoints, 63),
            )
            rows.append([name, label, digest])
    return rows


def test_datagram_has_real_ipv4_udp_addresses_ports_and_checksums():
    endpoints = nat_frames.FLOWS["source"][1]
    packet = nat_frames.datagram("before", "source", 0, endpoints, 63)
    ip = packet[:20]
    udp = packet[20:]

    assert ip[0] == 0x45
    assert struct.unpack("!H", ip[2:4])[0] == len(packet)
    assert checksum(ip) == 0
    assert socket.inet_ntoa(ip[12:16]) == endpoints[0]
    assert socket.inet_ntoa(ip[16:20]) == endpoints[2]
    assert struct.unpack("!HH", udp[:4]) == (endpoints[1], endpoints[3])
    pseudo = ip[12:20] + struct.pack("!BBH", 0, 17, len(udp))
    assert checksum(pseudo + udp) == 0


@pytest.mark.parametrize("phase", nat_frames.EXTENDED)
def test_replay_accepts_each_phase(phase):
    nat_frames.replay(phase, _valid_rows(phase))


@pytest.mark.parametrize("phase", nat_frames.EXTENDED)
def test_classify_rejects_wrong_port_ttl_link_delay_and_corruption(phase):
    name = "source"
    ingress, original, _ = nat_frames.FLOWS[name]
    packet = nat_frames.datagram(phase, name, 0, original, 63)

    wrong_port = nat_frames.datagram(
        phase, name, 0, (original[0], original[1], original[2], original[3] + 1), 63
    )
    wrong_ttl = nat_frames.datagram(phase, name, 0, original, 62)
    delayed = nat_frames.datagram(phase, name, 1, original, 63)
    corrupted = bytearray(packet)
    corrupted[-1] ^= 1

    for link, candidate in (
        (3 - ingress, wrong_port),
        (3 - ingress, wrong_ttl),
        (ingress, packet),
        (3 - ingress, delayed),
        (3 - ingress, bytes(corrupted)),
    ):
        with pytest.raises(ValueError):
            nat_frames.classify(phase, name, 0, link, candidate)


@pytest.mark.parametrize("phase", nat_frames.EXTENDED)
def test_replay_rejects_missing_delayed_or_corrupt_delivery(phase):
    rows = _valid_rows(phase)

    missing = rows[:-1]
    delayed = [row.copy() for row in rows]
    delayed[0][2] = delayed[1][2]
    corrupted = [row.copy() for row in rows]
    corrupted[0][1] = "unseen"
    corrupted[0][2] = None

    for candidate in (missing, delayed, corrupted):
        with pytest.raises(ValueError):
            nat_frames.replay(phase, candidate)


def test_configured_replay_rejects_unchanged_translated_flows():
    rows = _valid_rows("configured")
    for index, name in enumerate(nat_frames.FLOWS):
        if nat_frames.FLOWS[name][2] is not None:
            rows[index][1] = "unchanged"

    with pytest.raises(ValueError):
        nat_frames.replay("configured", rows)
