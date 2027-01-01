"""Decode the small set of fields used by LLDP discovery packet tests."""

LLDP_DESTINATION = bytes.fromhex("0180c200000e")
LLDP_ETHERTYPE = 0x88CC


def decode(frame: bytes) -> dict:
    """Return selected raw LLDP fields from an untagged Ethernet frame.

    Malformed frames raise ``ValueError``. Optional unknown TLVs are skipped.
    """
    if not isinstance(frame, bytes):
        raise TypeError("frame must be bytes")
    if len(frame) < 14:
        raise ValueError("truncated Ethernet header")
    if frame[:6] != LLDP_DESTINATION or int.from_bytes(frame[12:14], "big") != LLDP_ETHERTYPE:
        raise ValueError("not an untagged LLDP Ethernet frame")

    result = {
        "port": None,
        "name": None,
        "description": None,
        "port_description": None,
        "capabilities": False,
        "management": False,
    }
    seen = set()
    required = (1, 2, 3)
    position = 14
    required_index = 0
    ended = False

    while position + 2 <= len(frame):
        header = int.from_bytes(frame[position : position + 2], "big")
        position += 2
        kind, length = header >> 9, header & 0x1FF
        if position + length > len(frame):
            raise ValueError("truncated LLDP TLV")
        value = frame[position : position + length]
        position += length

        if kind == 0:
            if length != 0 or required_index != len(required):
                raise ValueError("invalid or premature LLDP end TLV")
            ended = True
            break

        if required_index < len(required):
            if kind != required[required_index]:
                raise ValueError("missing or out-of-order mandatory LLDP TLV")
            required_index += 1

        if 1 <= kind <= 7:
            if kind in seen:
                raise ValueError("repeated LLDP singleton TLV")
            seen.add(kind)

        if kind == 1 and length < 2:
            raise ValueError("invalid LLDP chassis ID")
        if kind == 2:
            if length < 2:
                raise ValueError("invalid LLDP port ID")
            result["port"] = value[1:]
        elif kind == 4:
            result["port_description"] = value
        elif kind == 5:
            result["name"] = value
        elif kind == 6:
            result["description"] = value
        elif kind == 7:
            if length != 4:
                raise ValueError("invalid LLDP system capabilities")
            result["capabilities"] = True
        elif kind == 8:
            result["management"] = True
        elif kind == 3 and length != 2:
            raise ValueError("invalid LLDP TTL")

    if not ended:
        raise ValueError("missing LLDP end TLV")
    return result
