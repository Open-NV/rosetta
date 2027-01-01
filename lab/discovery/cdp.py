"""Small, offline CDP wire codec for isolated network labs."""

from __future__ import annotations

import struct

_DESTINATION = bytes.fromhex("01000ccccccc")
_SOURCE = bytes.fromhex("020000002501")
_LLC = bytes.fromhex("aaaa0300000c2000")


def _checksum(data: bytes, *, cisco_odd_byte: bool = False) -> int:
    odd = len(data) % 2
    whole = data[:-1] if odd else data
    total = sum(struct.unpack(f"!{len(whole) // 2}H", whole))
    if odd:
        total += data[-1] if cisco_odd_byte else data[-1] << 8
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def _tlv(kind: int, value: bytes) -> bytes:
    return struct.pack("!HH", kind, len(value) + 4) + value


def encode(version: int, ttl: int) -> bytes:
    """Return one synthetic untagged Ethernet CDP advertisement."""
    if type(version) is not int or version not in (1, 2):
        raise ValueError("version must be 1 or 2")
    if not isinstance(ttl, int) or isinstance(ttl, bool) or not 1 <= ttl <= 255:
        raise ValueError("ttl must be an integer from 1 through 255")
    body = b"".join(
        (
            _tlv(1, b"peer-lab"),
            _tlv(3, b"Ethernet1"),
            _tlv(4, struct.pack("!I", 1)),
            _tlv(5, b"Lab-OS"),
            _tlv(6, b"Lab-Switch1"),
        )
    )
    if len(body) % 2:
        raise AssertionError("CDP body must have even length")
    cdp = bytearray(struct.pack("!BBH", version, ttl, 0) + body)
    struct.pack_into("!H", cdp, 2, _checksum(bytes(cdp)))
    llc_payload = _LLC + cdp
    length = len(llc_payload)
    frame = _DESTINATION + _SOURCE + struct.pack("!H", length) + llc_payload
    return frame + bytes(max(0, 60 - len(frame)))


def decode(frame: bytes) -> dict[str, int | str]:
    """Decode a CDP frame, rejecting malformed lengths and checksums."""
    if not isinstance(frame, bytes) or len(frame) < 14 + 8 + 4:
        raise ValueError("frame is too short")
    length = int.from_bytes(frame[12:14], "big")
    if not 12 <= length <= 1500:
        raise ValueError("frame is not an 802.3 length frame")
    end = 14 + length
    if end > len(frame):
        raise ValueError("invalid 802.3 length")
    if frame[:6] != _DESTINATION or frame[14:22] != _LLC:
        raise ValueError("invalid LLC/SNAP header")
    packet = frame[22:end]
    version, ttl, _ = struct.unpack_from("!BBH", packet)
    if version not in (1, 2):
        raise ValueError("invalid CDP version")
    if _checksum(packet) != 0 and _checksum(packet, cisco_odd_byte=True) != 0:
        raise ValueError("invalid CDP checksum")
    fields: dict[int, bytes] = {}
    offset = 4
    while offset < len(packet):
        if len(packet) - offset < 4:
            raise ValueError("truncated TLV header")
        kind, tlv_len = struct.unpack_from("!HH", packet, offset)
        if tlv_len < 4 or offset + tlv_len > len(packet):
            raise ValueError("invalid TLV length")
        if kind in (1, 3):
            if kind in fields:
                raise ValueError("duplicate required TLV")
            value = packet[offset + 4 : offset + tlv_len]
            if not value:
                raise ValueError("empty required TLV")
            fields[kind] = value
        offset += tlv_len
    if 1 not in fields or 3 not in fields:
        raise ValueError("device and port TLVs are required")
    try:
        device = fields[1].decode("ascii")
        port = fields[3].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("device and port must be ASCII") from exc
    if any(ord(char) < 32 or ord(char) == 127 for char in device + port):
        raise ValueError("device and port cannot contain control characters")
    source = ":".join(f"{byte:02x}" for byte in frame[6:12])
    return {"version": version, "ttl": ttl, "device": device, "port": port, "source": source}
