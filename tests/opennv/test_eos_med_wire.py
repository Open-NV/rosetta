"""Wire-level MED checks for the isolated synthetic EOS peer lab."""

import importlib.util
import struct
from pathlib import Path

import pytest

POLICY_PATH = Path(__file__).parents[2] / "lab/eos/policy/med_wire.py"
SPEC = importlib.util.spec_from_file_location("eos_med_wire", POLICY_PATH)
assert SPEC is not None and SPEC.loader is not None
MED_WIRE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MED_WIRE)
require_export_med = MED_WIRE.require_export_med

PEER_PATH = Path(__file__).parents[2] / "lab/eos/peer/peer_worker.py"
PEER_SPEC = importlib.util.spec_from_file_location("eos_peer_worker", PEER_PATH)
assert PEER_SPEC is not None and PEER_SPEC.loader is not None
PEER = importlib.util.module_from_spec(PEER_SPEC)
PEER_SPEC.loader.exec_module(PEER)


def attribute(flags=0x80, kind=4, value=struct.pack("!I", 137), extended=False):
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


def test_accepts_matching_med_and_extended_length_encoding():
    require_export_med(update(attribute()), 137)
    require_export_med(update(attribute(extended=True)), 137)


@pytest.mark.parametrize(
    "payload",
    [
        update(),
        update(attribute(value=struct.pack("!I", 138))),
        update(attribute() + attribute()),
        update(attribute(value=b"\x00\x89\x00")),
        update(attribute(flags=0x40)),
        update(attribute(flags=0xA0)),
        update(attribute(flags=0x84)),
    ],
)
def test_rejects_missing_wrong_duplicate_malformed_or_bad_flags(payload):
    with pytest.raises(ValueError):
        require_export_med(payload, 137)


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
        require_export_med(payload, 137)


def test_withdrawal_and_end_of_rib_do_not_require_med():
    require_export_med(update(announced=b"", withdrawn=b"\x18\xcb\x00\x71"), 137)
    require_export_med(b"\x00\x00\x00\x00", 137)


def test_compatible_with_peer_worker_update_parser():
    payload = PEER.make_update("203.0.113.0/24")[PEER.HEADER_LEN :]
    withdrawn, announced = PEER.parse_update(payload)
    assert withdrawn == []
    assert announced == ["203.0.113.0/24"]
    with pytest.raises(ValueError, match="exactly one MED"):
        require_export_med(payload, 137)
    attribute_offset = 4
    attribute_length = struct.unpack("!H", payload[2:4])[0]
    attributes = payload[attribute_offset : attribute_offset + attribute_length]
    nlri = payload[attribute_offset + attribute_length :]
    med_attributes = attributes + attribute()
    med_payload = b"\x00\x00" + struct.pack("!H", len(med_attributes)) + med_attributes + nlri
    assert PEER.parse_update(med_payload) == ([], ["203.0.113.0/24"])
    require_export_med(med_payload, 137)


@pytest.mark.parametrize("expected", [-1, 0x1_0000_0000, True])
def test_rejects_invalid_expected_med(expected):
    with pytest.raises(ValueError):
        require_export_med(update(attribute()), expected)
