"""Decode the fixed transmitter's Ethernet/IPv6 PREF64 RA capture offline."""

from ipaddress import IPv6Address, IPv6Network

_ETHERNET_DESTINATION = bytes.fromhex("333300000001")
_ETHERNET_SOURCE = bytes.fromhex("525400123456")
_IPV6_DESTINATION = IPv6Address("ff02::1").packed
_OPTION_PREFIX_LENGTHS = (96, 64, 56, 48, 40, 32)


def _invalid() -> ValueError:
    return ValueError("invalid Router Advertisement frame")


def _checksum_valid(source: bytes, destination: bytes, packet: bytes) -> bool:
    pseudo_header = source + destination + len(packet).to_bytes(4, "big") + b"\x00\x00\x00\x3a"
    data = pseudo_header + packet
    if len(data) % 2:
        data += b"\x00"
    total = sum(int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return total == 0xFFFF


def decode(frame: bytes) -> dict[str, int]:
    """Return PREF64 prefix/lifetime pairs from one constrained RA frame.

    The input must be an untagged Ethernet II frame from the fixed transmitter,
    carrying an IPv6 Router Advertisement directly to the all-nodes address.
    All malformed or out-of-scope input raises the same ValueError.
    """
    if type(frame) is not bytes or len(frame) < 14 + 40 + 8:
        raise _invalid()
    if frame[:6] != _ETHERNET_DESTINATION or frame[6:12] != _ETHERNET_SOURCE:
        raise _invalid()
    if frame[12:14] != b"\x86\xdd":
        raise _invalid()

    ipv6 = frame[14:]
    if ipv6[0] >> 4 != 6:
        raise _invalid()
    payload_length = int.from_bytes(ipv6[4:6], "big")
    if payload_length != len(ipv6) - 40:
        raise _invalid()
    if ipv6[6] != 58 or ipv6[7] != 255:
        raise _invalid()
    source, destination = ipv6[8:24], ipv6[24:40]
    if not IPv6Address(source).is_link_local or destination != _IPV6_DESTINATION:
        raise _invalid()

    packet = ipv6[40:]
    # RFC 4861 section 4.2: 8-byte ICMP header plus the 8-byte RA fixed body.
    if len(packet) < 16 or packet[0] != 134 or packet[1] != 0:
        raise _invalid()
    if not _checksum_valid(source, destination, packet):
        raise _invalid()

    prefixes: dict[str, int] = {}
    offset = 16
    while offset < len(packet):
        if offset + 2 > len(packet):
            raise _invalid()
        option_type, length_units = packet[offset], packet[offset + 1]
        option_length = length_units * 8
        if length_units == 0 or offset + option_length > len(packet):
            raise _invalid()
        option = packet[offset : offset + option_length]
        if option_type == 38:
            if length_units != 2:
                raise _invalid()
            lifetime_plc = int.from_bytes(option[2:4], "big")
            lifetime_units, plc = lifetime_plc >> 3, lifetime_plc & 0x7
            if plc >= len(_OPTION_PREFIX_LENGTHS):
                raise _invalid()
            prefix_length = _OPTION_PREFIX_LENGTHS[plc]
            prefix_bits = int.from_bytes(option[4:16], "big")
            unused_bits = 96 - prefix_length
            if unused_bits and prefix_bits & ((1 << unused_bits) - 1):
                raise _invalid()
            network = IPv6Network((IPv6Address(option[4:16] + b"\x00\x00\x00\x00"), prefix_length))
            canonical = str(network)
            if canonical in prefixes:
                raise _invalid()
            prefixes[canonical] = lifetime_units * 8
        offset += option_length
    return prefixes
