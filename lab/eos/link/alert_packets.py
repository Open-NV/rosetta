"""Small decoders for the isolated EOS link-alert guest."""

from __future__ import annotations

import re
from typing import Optional, Tuple

_TRAP_OID = (1, 3, 6, 1, 6, 3, 1, 1, 4, 1, 0)
_LINK_DOWN_OID = (1, 3, 6, 1, 6, 3, 1, 1, 5, 3)
_LINK_UP_OID = (1, 3, 6, 1, 6, 3, 1, 1, 5, 4)
_IFINDEX_PREFIX = (1, 3, 6, 1, 2, 1, 2, 2, 1, 1)
_SYSLOG_TAG = "%LINEPROTO-5-UPDOWN:"
_SYSLOG = re.compile(
    r".*%LINEPROTO-5-UPDOWN:\s*Line protocol on Interface Ethernet([0-9]+)"
    r"(?:\s+\(VRF [^)]+\))?, changed state to (up|down)\s*"
)


def _tlv(data: bytes, offset: int, expected: Optional[int] = None) -> Tuple[int, bytes, int]:
    if offset + 2 > len(data):
        raise ValueError("truncated BER item")
    tag = data[offset]
    if expected is not None and tag != expected:
        raise ValueError("unexpected BER item")
    first = data[offset + 1]
    pos = offset + 2
    if first < 0x80:
        size = first
    else:
        count = first & 0x7F
        if count == 0 or count > 4 or pos + count > len(data):
            raise ValueError("invalid BER length")
        if data[pos] == 0:
            raise ValueError("non-canonical BER length")
        size = int.from_bytes(data[pos : pos + count], "big")
        if size < 0x80:
            raise ValueError("non-canonical BER length")
        pos += count
    end = pos + size
    if end > len(data):
        raise ValueError("truncated BER value")
    return tag, data[pos:end], end


def _integer(value: bytes) -> int:
    if not value:
        raise ValueError("empty BER integer")
    if len(value) > 1 and (
        value[0] == 0 and value[1] < 0x80 or value[0] == 0xFF and value[1] >= 0x80
    ):
        raise ValueError("non-canonical BER integer")
    return int.from_bytes(value, "big", signed=True)


def _oid(value: bytes) -> Tuple[int, ...]:
    if not value:
        raise ValueError("empty BER object identifier")
    encoded: list[int] = []
    number = 0
    at_start = True
    for octet in value:
        if at_start and octet == 0x80:
            raise ValueError("non-canonical BER object identifier")
        number = (number << 7) | (octet & 0x7F)
        at_start = False
        if octet < 0x80:
            encoded.append(number)
            number = 0
            at_start = True
    if not at_start or not encoded:
        raise ValueError("invalid BER object identifier")
    first = encoded.pop(0)
    if first < 40:
        return (0, first, *encoded)
    if first < 80:
        return (1, first - 40, *encoded)
    return (2, first - 80, *encoded)


def trap(packet: bytes, community: bytes) -> Optional[Tuple[int, str]]:
    """Decode an SNMPv2c linkDown/linkUp notification for this lab."""
    outer_tag, outer, end = _tlv(packet, 0, 0x30)
    del outer_tag
    if end != len(packet):
        raise ValueError("trailing SNMP bytes")
    pos = 0
    _, version, pos = _tlv(outer, pos, 0x02)
    if _integer(version) != 1:
        raise ValueError("unsupported SNMP version")
    _, actual_community, pos = _tlv(outer, pos, 0x04)
    if actual_community != community:
        raise ValueError("wrong SNMP community")
    _, pdu, pos = _tlv(outer, pos, 0xA7)
    if pos != len(outer):
        raise ValueError("trailing SNMP fields")
    pdu_pos = 0
    for _ in range(3):
        _, integer, pdu_pos = _tlv(pdu, pdu_pos, 0x02)
        _integer(integer)
    _, bindings, pdu_pos = _tlv(pdu, pdu_pos, 0x30)
    if pdu_pos != len(pdu):
        raise ValueError("trailing SNMP PDU fields")
    varbinds: list[tuple[tuple[int, ...], int, bytes]] = []
    bind_pos = 0
    while bind_pos < len(bindings):
        _, binding, bind_pos = _tlv(bindings, bind_pos, 0x30)
        item_pos = 0
        _, name, item_pos = _tlv(binding, item_pos, 0x06)
        oid = _oid(name)
        tag, value, item_pos = _tlv(binding, item_pos)
        if item_pos != len(binding):
            raise ValueError("trailing SNMP varbind fields")
        varbinds.append((oid, tag, value))
    identifiers = [(tag, value) for oid, tag, value in varbinds if oid == _TRAP_OID]
    if len(identifiers) != 1 or identifiers[0][0] != 0x06:
        raise ValueError("missing or invalid trap identifier")
    trap_oid = _oid(identifiers[0][1])
    if trap_oid not in (_LINK_DOWN_OID, _LINK_UP_OID):
        return None
    indices: list[int] = []
    for oid, tag, value in varbinds:
        if oid[: len(_IFINDEX_PREFIX)] != _IFINDEX_PREFIX or len(oid) != len(_IFINDEX_PREFIX) + 1:
            continue
        suffix = oid[-1]
        if tag != 0x02:
            raise ValueError("invalid ifIndex value")
        if _integer(value) != suffix:
            raise ValueError("ifIndex does not match its OID")
        indices.append(suffix)
    if len(indices) != 1 or indices[0] <= 0:
        raise ValueError("missing or conflicting ifIndex")
    return indices[0], "down" if trap_oid == _LINK_DOWN_OID else "up"


def syslog(packet: bytes) -> Optional[Tuple[int, str]]:
    """Decode the EOS line protocol alert, allowing a syslog header."""
    try:
        message = packet.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("non-ASCII syslog packet") from exc
    if _SYSLOG_TAG not in message:
        return None
    match = _SYSLOG.fullmatch(message)
    if match is None:
        raise ValueError("malformed line protocol alert")
    return int(match.group(1)), match.group(2)
