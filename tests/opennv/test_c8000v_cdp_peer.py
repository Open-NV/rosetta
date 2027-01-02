"""Offline checks for the standalone C8000V passive CDP peer observer."""

from __future__ import annotations

import importlib.util
import struct
from pathlib import Path

import pytest

from lab.discovery.cdp import encode

PATH = Path(__file__).parents[2] / "lab/c8000v/cdp_peer.py"
SPEC = importlib.util.spec_from_file_location("c8000v_cdp_peer", PATH)
peer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(peer)


def source_frame(mac, *, version=2, encoded=None):
    frame = bytearray(encode(version, 45) if encoded is None else encoded)
    frame[6:12] = mac
    return bytes(frame)


def cisco_odd_frame(mac):
    frame = bytearray(encode(2, 45))
    length = int.from_bytes(frame[12:14], "big")
    packet = bytearray(frame[22 : 14 + length])
    packet.extend(struct.pack("!HH", 0x7777, 5) + b"x")
    packet[2:4] = b"\x00\x00"
    whole = packet[:-1]
    total = sum(struct.unpack("!" + "H" * (len(whole) // 2), whole)) + packet[-1]
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    packet[2:4] = ((~total) & 0xFFFF).to_bytes(2, "big")
    llc_packet = frame[14:22] + packet
    frame[6:12] = mac
    frame[12:14] = len(llc_packet).to_bytes(2, "big")
    return bytes(frame[:14] + llc_packet)


@pytest.mark.parametrize("link", [0, 1])
def test_accepts_fixed_source_mac_and_counts_tlvs_4_5_6(link):
    mac = peer.LINKS[link][2]
    assert peer.parse(source_frame(mac), mac) == (1, 1, 1)


def test_accepts_cisco_odd_byte_checksum_variant():
    mac = peer.LINKS[0][2]
    packet = cisco_odd_frame(mac)
    assert len(packet[22 : int.from_bytes(packet[12:14], "big") + 14]) % 2 == 1
    assert peer.checksum_valid(packet[22 : int.from_bytes(packet[12:14], "big") + 14], True)
    assert peer.parse(packet, mac) == (1, 1, 1)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda f: f[:6] + bytes.fromhex("525400123499") + f[12:],
        lambda f: f[:12] + b"\x81\x00" + f[14:],
        lambda f: f[:12] + b"\x05\xdc" + f[14:],
        lambda f: f[:22] + b"\x01" + f[23:],
        lambda f: f[:14] + bytes(8) + f[22:],
        lambda f: f[:12] + (len(f) - 13).to_bytes(2, "big") + f[14:],
    ],
)
def test_rejects_wrong_source_vlan_invalid_checksum_or_lengths(mutate):
    mac = peer.LINKS[0][2]
    assert peer.parse(mutate(source_frame(mac)), mac) is None


def test_rejects_non_v2_and_wrong_link_mac():
    mac = peer.LINKS[0][2]
    assert peer.parse(source_frame(mac, version=1), mac) is None
    assert peer.parse(source_frame(peer.LINKS[1][2]), mac) is None


def test_counts_fail_closed_above_99():
    counts = [99, 0, 0, 0]
    with pytest.raises(OverflowError):
        peer.increment(counts, (1, 0, 0))
    assert counts == [99, 0, 0, 0]


def test_standalone_source_has_no_nonstandard_imports():
    source = PATH.read_text(encoding="utf-8")
    assert "from lab." not in source
    assert "from acl6_peer" not in source
