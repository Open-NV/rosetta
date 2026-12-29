"""Wire-level standard-community checks for the synthetic EOS peer lab."""

import struct

import pytest

from lab.eos.policy.community_wire import require_export_community


def attribute(flags=0xC0, kind=8, value=struct.pack("!I", (64512 << 16) | 120), extended=False):
    if extended:
        flags |= 0x10
        length = struct.pack("!H", len(value))
    else:
        length = bytes([len(value)])
    return bytes([flags, kind]) + length + value


def update(attributes=b"", announced=b"\x18\xcb\x00\x71", withdrawn=b""):
    return (
        struct.pack("!H", len(withdrawn))
        + withdrawn
        + struct.pack("!H", len(attributes))
        + attributes
        + announced
    )


def test_accepts_exact_community_and_extended_length_encoding():
    require_export_community(update(attribute()), True)
    require_export_community(update(attribute(extended=True)), True)


def test_accepts_announcement_without_standard_community():
    require_export_community(update(), False)


@pytest.mark.parametrize(
    "payload",
    [
        update(attribute(value=struct.pack("!I", (64512 << 16) | 121))),
        update(attribute(value=struct.pack("!II", (64512 << 16) | 120, (64512 << 16) | 120))),
        update(attribute(value=struct.pack("!II", (64512 << 16) | 120, (64512 << 16) | 121))),
        update(attribute(flags=0x80)),
        update(attribute(flags=0xE0)),
        update(attribute(flags=0xC4)),
        update(attribute(value=b"")),
        update(attribute(value=b"\x00\x01\x02")),
        update(attribute() + attribute()),
        update(attribute(kind=16, value=b"\x00" * 8)),
        update(attribute(kind=32, value=b"\x00" * 12)),
    ],
)
def test_rejects_wrong_duplicate_malformed_or_ambiguous_communities(payload):
    with pytest.raises(ValueError):
        require_export_community(payload, True)


@pytest.mark.parametrize(
    "payload",
    [
        update(attribute()),
        update(attribute(kind=16, value=b"\x00" * 8)),
        update(attribute(kind=32, value=b"\x00" * 12)),
    ],
)
def test_rejects_any_community_attribute_when_none_is_expected(payload):
    with pytest.raises(ValueError):
        require_export_community(payload, False)


@pytest.mark.parametrize(
    "payload",
    [
        b"\x00\x00\x00",
        b"\x00\x05\x18\x01\x02",
        update(attribute())[:-1],
        update(attribute()[:-1]),
        update(attribute()) + b"\x21\x01",
        update(attribute(), announced=b"\x21\xc6\x33\x64"),
    ],
)
def test_rejects_truncation_and_malformed_nlri(payload):
    with pytest.raises(ValueError):
        require_export_community(payload, True)


def test_withdrawal_and_end_of_rib_do_not_require_community_state():
    require_export_community(update(announced=b"", withdrawn=b"\x18\xcb\x00\x71"), True)
    require_export_community(b"\x00\x00\x00\x00", True)


@pytest.mark.parametrize("expected", [0, 1, None])
def test_rejects_non_boolean_expectation(expected):
    with pytest.raises(ValueError):
        require_export_community(update(attribute()), expected)
