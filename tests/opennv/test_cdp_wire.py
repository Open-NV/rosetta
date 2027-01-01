"""Offline wire-level checks for the isolated CDP codec."""

from __future__ import annotations

import struct

import pytest

from lab.discovery.cdp import decode, encode


@pytest.mark.parametrize("version", [1, 2])
def test_synthetic_advertisement_round_trips(version: int) -> None:
    frame = encode(version, 90)
    assert int.from_bytes(frame[12:14], "big") == len(frame) - 14
    assert len(frame) >= 60
    assert decode(frame) == {
        "version": version,
        "ttl": 90,
        "device": "peer-lab",
        "port": "Ethernet1",
        "source": "02:00:00:00:25:01",
    }


def _with_unknown_tlv(frame: bytes) -> bytes:
    length = int.from_bytes(frame[12:14], "big")
    packet = bytearray(frame[22 : 14 + length])
    packet.extend(struct.pack("!HH", 0x7777, 5) + b"x")
    packet[2:4] = b"\x00\x00"
    even_end = len(packet) - (len(packet) % 2)
    total = sum(int.from_bytes(packet[i : i + 2], "big") for i in range(0, even_end, 2))
    if len(packet) % 2:
        total += packet[-1]
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    packet[2:4] = ((~total) & 0xFFFF).to_bytes(2, "big")
    llc_payload = frame[14:22] + packet
    return frame[:12] + len(llc_payload).to_bytes(2, "big") + llc_payload


def test_unknown_optional_tlv_and_ethernet_padding_are_accepted() -> None:
    frame = _with_unknown_tlv(encode(2, 120))
    assert decode(frame + b"\x00" * 12)["device"] == "peer-lab"


def test_lldpd_1_0_16_odd_length_lab_frame() -> None:
    frame = bytes.fromhex(
        "01000ccccccc020000002600003daaaa0300000c20000206fb070001000d"
        "736f6e69632d6c61620003000d45746865726e6574300004000800000011"
        "000500074c61620006000854657374"
    )
    assert decode(frame) == {
        "version": 2,
        "ttl": 6,
        "device": "sonic-lab",
        "port": "Ethernet0",
        "source": "02:00:00:00:26:00",
    }


@pytest.mark.parametrize(
    "mutate",
    [
        lambda f: f[:12] + b"\x05\xdc" + f[14:],
        lambda f: f[:22] + bytes([f[22] ^ 1]) + f[23:],
        lambda f: f[:29] + bytes([f[29] ^ 1]) + f[30:],
        lambda f: f[:14] + b"\x00" * 8 + f[22:],
    ],
)
def test_corrupt_frames_raise_value_error(mutate) -> None:
    with pytest.raises(ValueError):
        decode(mutate(encode(2, 90)))


def test_invalid_encoder_arguments_raise_value_error() -> None:
    with pytest.raises(ValueError):
        encode(3, 90)
    with pytest.raises(ValueError):
        encode(True, 90)
    with pytest.raises(ValueError):
        encode(2, 0)
