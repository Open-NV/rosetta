"""Small, strict Ethernet/IPv4/UDP/VXLAN codec for isolated probes."""

import ipaddress
import struct


def _checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\0"
    total = sum(struct.unpack(f"!{len(data) // 2}H", data))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def _mac(value: bytes, name: str) -> bytes:
    if not isinstance(value, bytes) or len(value) != 6:
        raise ValueError(f"{name} must be six bytes")
    return value


def wrap(
    inner: bytes,
    src_mac: bytes,
    dst_mac: bytes,
    src_ip: str,
    dst_ip: str,
    vni: int,
    port: int = 4789,
) -> bytes:
    """Wrap an untagged Ethernet probe in IPv4, UDP and VXLAN."""
    _mac(src_mac, "source MAC")
    _mac(dst_mac, "destination MAC")
    if not isinstance(inner, bytes) or len(inner) < 60:
        raise ValueError("inner Ethernet frame must contain at least 60 bytes")
    if int.from_bytes(inner[12:14], "big") in (0x8100, 0x88A8, 0x9100):
        raise ValueError("inner Ethernet frame must be untagged")
    if not isinstance(vni, int) or isinstance(vni, bool) or not 0 <= vni <= 0xFFFFFF:
        raise ValueError("VNI must be a 24-bit integer")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError("UDP destination port must be in 1..65535")
    try:
        source = ipaddress.IPv4Address(src_ip).packed
        destination = ipaddress.IPv4Address(dst_ip).packed
    except ipaddress.AddressValueError as exc:
        raise ValueError("source and destination must be IPv4 addresses") from exc

    vxlan = b"\x08\0\0\0" + vni.to_bytes(3, "big") + b"\0" + inner
    udp_length = 8 + len(vxlan)
    udp_zero = struct.pack("!HHHH", 55000, port, udp_length, 0)
    pseudo = source + destination + b"\0\x11" + struct.pack("!H", udp_length)
    udp_checksum = _checksum(pseudo + udp_zero + vxlan) or 0xFFFF
    udp = struct.pack("!HHHH", 55000, port, udp_length, udp_checksum) + vxlan

    total_length = 20 + len(udp)
    if total_length > 65535:
        raise ValueError("encapsulated IPv4 packet is too large")
    ip_zero = struct.pack(
        "!BBHHHBBH4s4s", 0x45, 0, total_length, 0, 0x4000, 64, 17, 0, source, destination
    )
    ip_checksum = _checksum(ip_zero)
    ipv4 = ip_zero[:10] + struct.pack("!H", ip_checksum) + ip_zero[12:]
    return dst_mac + src_mac + b"\x08\x00" + ipv4 + udp


def unwrap(frame: bytes, port: int = 4789) -> tuple[str, str, int, bytes]:
    """Decode and validate an Ethernet/IPv4/UDP/VXLAN frame."""
    if not isinstance(frame, bytes) or len(frame) < 14 + 20 + 8 + 8 + 60:
        raise ValueError("truncated VXLAN Ethernet frame")
    if frame[12:14] != b"\x08\x00":
        raise ValueError("outer Ethernet frame is not IPv4")
    ip = frame[14:]
    if ip[0] >> 4 != 4:
        raise ValueError("outer packet is not IPv4")
    ihl = (ip[0] & 0x0F) * 4
    if ihl < 20 or len(ip) < ihl:
        raise ValueError("invalid IPv4 header length")
    total_length = int.from_bytes(ip[2:4], "big")
    if total_length < ihl + 8 + 8 + 60 or len(ip) != total_length:
        raise ValueError("invalid IPv4 packet length")
    if ip[9] != 17:
        raise ValueError("IPv4 payload is not UDP")
    if int.from_bytes(ip[6:8], "big") & 0x3FFF:
        raise ValueError("fragmented IPv4 packets are unsupported")
    if _checksum(ip[:ihl]) != 0:
        raise ValueError("invalid IPv4 header checksum")
    udp = ip[ihl:total_length]
    source_port, destination_port, udp_length, received_checksum = struct.unpack("!HHHH", udp[:8])
    del source_port
    if destination_port != port:
        raise ValueError("unexpected UDP destination port")
    if udp_length != len(udp) or udp_length < 16 + 60:
        raise ValueError("invalid UDP length")
    if received_checksum:
        pseudo = ip[12:20] + b"\0\x11" + struct.pack("!H", udp_length)
        if _checksum(pseudo + udp) != 0:
            raise ValueError("invalid UDP checksum")
    vxlan = udp[8:]
    if vxlan[0] != 0x08 or vxlan[1:4] != b"\0\0\0" or vxlan[7] != 0:
        raise ValueError("invalid VXLAN flags or reserved bits")
    vni = int.from_bytes(vxlan[4:7], "big")
    inner = vxlan[8:]
    if len(inner) < 60:
        raise ValueError("inner Ethernet frame must contain at least 60 bytes")
    if int.from_bytes(inner[12:14], "big") in (0x8100, 0x88A8, 0x9100):
        raise ValueError("inner Ethernet frame must be untagged")
    return str(ipaddress.IPv4Address(ip[12:16])), str(ipaddress.IPv4Address(ip[16:20])), vni, inner
