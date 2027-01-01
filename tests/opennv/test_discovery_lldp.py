"""Checks for the isolated LLDP Ethernet frame decoder."""

import struct

import pytest

from lab.discovery.lldp import decode


def tlv(kind: int, value: bytes = b"") -> bytes:
    return struct.pack("!H", kind << 9 | len(value)) + value


def frame(
    *items: bytes, destination: bytes = bytes.fromhex("0180c200000e"), ethertype: int = 0x88CC
) -> bytes:
    return (
        destination + bytes.fromhex("020000000001") + struct.pack("!H", ethertype) + b"".join(items)
    )


def valid(*optional: bytes) -> bytes:
    return frame(
        tlv(1, b"\x04chassis"),
        tlv(2, b"\x05Ethernet9"),
        tlv(3, b"\x00\x78"),
        *optional,
        tlv(0),
    )


def test_decode_returns_selected_fields_as_raw_bytes():
    decoded = decode(
        valid(
            tlv(4, b"uplink"),
            tlv(5, b"switch-a"),
            tlv(6, b"a description"),
            tlv(7, b"\x00\x04\x00\x04"),
            tlv(8, b"addr"),
        )
    )
    assert decoded == {
        "port": b"Ethernet9",
        "name": b"switch-a",
        "description": b"a description",
        "port_description": b"uplink",
        "capabilities": True,
        "management": True,
    }


def test_missing_optional_fields_are_none_or_false():
    assert decode(valid()) == {
        "port": b"Ethernet9",
        "name": None,
        "description": None,
        "port_description": None,
        "capabilities": False,
        "management": False,
    }


def test_repeated_management_address_is_allowed_and_unknown_tlvs_ignored():
    assert (
        decode(valid(tlv(8, b"one"), tlv(127, b"x"), tlv(127, b"y"), tlv(8, b"two")))["management"]
        is True
    )


@pytest.mark.parametrize(
    "packet",
    [
        b"short",
        frame(tlv(1, b"\x04c"), tlv(2, b"\x05p"), tlv(3, b"\x00\x01")),
        frame(tlv(1, b"\x04c"), tlv(3, b"\x00\x01"), tlv(2, b"\x05p"), tlv(0)),
        frame(
            tlv(1, b"\x04c"),
            tlv(2, b"\x05p"),
            tlv(3, b"\x00\x01"),
            tlv(5, b"a"),
            tlv(5, b"b"),
            tlv(0),
        ),
        frame(tlv(1, b"\x04c"), tlv(2, b"\x05p"), tlv(3, b"\x00\x01"), tlv(0, b"x")),
        frame(tlv(1, b"\x04c"), tlv(2, b"\x05p"), tlv(3, b"\x00\x01"), tlv(5, b"z")),
        frame(
            tlv(1, b"\x04c"),
            tlv(2, b"\x05p"),
            tlv(3, b"\x00\x01"),
            struct.pack("!H", 5 << 9 | 3) + b"x",
            tlv(0),
        ),
        frame(
            tlv(1, b"\x04c"), tlv(2, b"\x05p"), tlv(3, b"\x00\x01"), tlv(0), destination=b"\x00" * 6
        ),
        frame(tlv(1, b"\x04c"), tlv(2, b"\x05p"), tlv(3, b"\x00\x01"), tlv(0), ethertype=0x8100),
    ],
)
def test_rejects_malformed_or_non_lldp_frames(packet):
    with pytest.raises(ValueError):
        decode(packet)


def test_rejects_vlan_tagged_frame():
    tagged = bytes.fromhex("0180c200000e0200000000018100000188cc") + valid()[14:]
    with pytest.raises(ValueError):
        decode(tagged)
