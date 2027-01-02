"""Tests for the minimal cEOS VXLAN probe wire codec."""

import pytest

from lab.eos.vxlan.wire import unwrap, wrap

INNER = bytes.fromhex(
    "00112233445566778899aabb0800"
    "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f"
    "202122232425262728292a2b2c2d"
)
LITERAL_FRAME = bytes.fromhex(
    "102030405060aabbccddeeff0800450000600000400040114e56c0000201c6336402"
    "d6d812b5004cb4e3080000001234560000112233445566778899aabb0800"
    "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f"
    "202122232425262728292a2b2c2d"
)


def test_wrap_matches_literal_frame_and_unwraps_it():
    assert (
        wrap(
            INNER,
            bytes.fromhex("aabbccddeeff"),
            bytes.fromhex("102030405060"),
            "192.0.2.1",
            "198.51.100.2",
            0x123456,
        )
        == LITERAL_FRAME
    )
    assert unwrap(LITERAL_FRAME) == ("192.0.2.1", "198.51.100.2", 0x123456, INNER)


@pytest.mark.parametrize(
    "offset, replacement",
    [
        (14, b"\x46"),  # IHL claims options not present
        (20, b"\x00\x00"),  # invalid IPv4 checksum
        (20 + 6, b"\x20\x00"),  # noninitial fragment
        (14 + 20 + 2, b"\x00\x01"),  # incorrect UDP length
        (14 + 20 + 6, b"\x01\x02"),  # invalid UDP checksum
        (14 + 20 + 8, b"\x00"),  # VXLAN I flag missing
        (14 + 20 + 8 + 1, b"\x01"),  # reserved VXLAN bit
        (14 + 20 + 8 + 7, b"\x01"),  # reserved VXLAN byte
    ],
)
def test_unwrap_rejects_malformed_frames(offset, replacement):
    packet = bytearray(LITERAL_FRAME)
    packet[offset : offset + len(replacement)] = replacement
    with pytest.raises(ValueError):
        unwrap(bytes(packet))


def test_unwrap_rejects_wrong_port_and_short_or_tagged_inner_frame():
    with pytest.raises(ValueError):
        unwrap(LITERAL_FRAME, port=9999)
    with pytest.raises(ValueError):
        wrap(INNER[:59], b"\0" * 6, b"\1" * 6, "192.0.2.1", "198.51.100.2", 1)
    tagged = b"\0" * 12 + b"\x81\x00" + b"\0" * 46
    with pytest.raises(ValueError):
        wrap(tagged, b"\0" * 6, b"\1" * 6, "192.0.2.1", "198.51.100.2", 1)
