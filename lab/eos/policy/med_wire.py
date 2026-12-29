"""Strict MED validation for synthetic IPv4 BGP UPDATE messages."""


def require_export_med(payload: bytes, expected: int) -> None:
    """Require exactly one valid MED with *expected* on an IPv4 announcement.

    ``payload`` is the UPDATE body, without the nineteen-byte BGP header. A
    withdrawal-only UPDATE or IPv4 end-of-rib marker has no export MED to check.
    """
    if (
        not isinstance(expected, int)
        or isinstance(expected, bool)
        or not 0 <= expected <= 0xFFFFFFFF
    ):
        raise ValueError("expected MED must be an unsigned 32-bit integer")
    announced, attributes = ipv4_update_attributes(payload)
    med_values = []
    for flags, attribute_type, value in attributes:
        length = len(value)
        if attribute_type == 4:
            if flags not in (0x80, 0x90):
                raise ValueError("MED has invalid optional, transitive, partial, or reserved flags")
            if length != 4:
                raise ValueError("MED attribute must contain exactly four octets")
            med_values.append(int.from_bytes(value, "big"))

    if not announced:
        return
    if len(med_values) != 1:
        raise ValueError("IPv4 announcement must contain exactly one MED attribute")
    if med_values[0] != expected:
        raise ValueError(f"exported MED {med_values[0]} does not match expected MED {expected}")


def ipv4_update_attributes(payload: bytes):
    """Decode the shared framing once per check, rejecting malformed NLRI and lengths."""
    if not isinstance(payload, bytes):
        raise ValueError("BGP UPDATE payload must be bytes")
    if len(payload) < 4:
        raise ValueError("truncated BGP UPDATE body")

    withdrawn_length = int.from_bytes(payload[:2], "big")
    attribute_length_offset = 2 + withdrawn_length
    if attribute_length_offset + 2 > len(payload):
        raise ValueError("truncated withdrawn-routes field")
    withdrawn = payload[2:attribute_length_offset]
    _validate_ipv4_nlri(withdrawn)

    attribute_length = int.from_bytes(
        payload[attribute_length_offset : attribute_length_offset + 2], "big"
    )
    attributes_offset = attribute_length_offset + 2
    nlri_offset = attributes_offset + attribute_length
    if nlri_offset > len(payload):
        raise ValueError("truncated path-attributes field")
    attributes = payload[attributes_offset:nlri_offset]
    announced = payload[nlri_offset:]
    _validate_ipv4_nlri(announced)

    decoded = []
    offset = 0
    while offset < len(attributes):
        if len(attributes) - offset < 3:
            raise ValueError("truncated path-attribute header")
        flags = attributes[offset]
        attribute_type = attributes[offset + 1]
        offset += 2
        if flags & 0x10:
            if len(attributes) - offset < 2:
                raise ValueError("truncated extended path-attribute length")
            length = int.from_bytes(attributes[offset : offset + 2], "big")
            offset += 2
        else:
            length = attributes[offset]
            offset += 1
        if len(attributes) - offset < length:
            raise ValueError("truncated path-attribute value")
        value = attributes[offset : offset + length]
        offset += length
        decoded.append((flags, attribute_type, value))
    return announced, decoded


def _validate_ipv4_nlri(data: bytes) -> None:
    offset = 0
    while offset < len(data):
        prefix_length = data[offset]
        offset += 1
        if prefix_length > 32:
            raise ValueError("unsupported non-IPv4 NLRI length")
        octets = (prefix_length + 7) // 8
        if len(data) - offset < octets:
            raise ValueError("truncated IPv4 NLRI")
        if prefix_length % 8 and octets:
            unused_mask = (1 << (8 - prefix_length % 8)) - 1
            if data[offset + octets - 1] & unused_mask:
                raise ValueError("IPv4 NLRI has nonzero unused prefix bits")
        offset += octets
