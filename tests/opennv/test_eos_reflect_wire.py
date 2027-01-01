"""Wire parser coverage for the fixed two-client route-reflector worker."""

import ipaddress
import struct

import pytest

from lab.eos.peer.peer_worker import encode_nlri
from lab.eos.peer.reflect_wire import parse_reflected_update

REFLECTOR = "192.0.2.101"
CLIENT_A = "192.0.2.102"
PREFIX = "203.0.113.0/24"


def attribute(flags: int, kind: int, value: bytes) -> bytes:
    return bytes((flags, kind, len(value))) + value


def announcement() -> bytes:
    attrs = b"".join(
        (
            attribute(0x40, 1, b"\x00"),
            attribute(0x40, 2, b""),
            attribute(0x40, 3, ipaddress.IPv4Address(CLIENT_A).packed),
            attribute(0x40, 5, struct.pack("!I", 100)),
            attribute(0x80, 9, ipaddress.IPv4Address(CLIENT_A).packed),
            attribute(0x80, 10, ipaddress.IPv4Address(REFLECTOR).packed),
        )
    )
    return b"\x00\x00" + struct.pack("!H", len(attrs)) + attrs + encode_nlri(PREFIX)


def withdrawal() -> bytes:
    route = encode_nlri(PREFIX)
    return struct.pack("!H", len(route)) + route + b"\x00\x00"


def test_accepts_exact_reflected_announcement():
    assert parse_reflected_update(
        announcement(), prefix=PREFIX, originator=CLIENT_A, next_hop=CLIENT_A
    ) == {
        "event": "announcement",
        "originator_id": CLIENT_A,
        "cluster_list": [REFLECTOR],
        "next_hop": CLIENT_A,
        "local_pref": 100,
    }


def test_accepts_actual_withdrawal():
    assert parse_reflected_update(
        withdrawal(), prefix=PREFIX, originator=CLIENT_A, next_hop=CLIENT_A
    ) == {"event": "withdrawal"}


@pytest.mark.parametrize(
    "payload",
    [
        announcement()[:-1],
        announcement() + encode_nlri("198.51.100.0/24"),
        announcement().replace(ipaddress.IPv4Address(REFLECTOR).packed, b"\xc0\x00\x02\xfe"),
        announcement().replace(ipaddress.IPv4Address(CLIENT_A).packed, b"\xc0\x00\x02\xfe", 1),
        withdrawal()[:-1],
    ],
)
def test_rejects_malformed_or_mismatched_reflection(payload):
    with pytest.raises(Exception):
        parse_reflected_update(payload, prefix=PREFIX, originator=CLIENT_A, next_hop=CLIENT_A)
