"""Small standalone iBGP EVPN wire codec for isolated EOS labs.

This module only builds/parses the fixed IPv4 VXLAN EVPN subset used by the
lab. It does not open sockets. Wire formats follow RFC 4760, RFC 7432 and RFC
8365; the 24-bit EVPN label field carries the VNI when VXLAN is signaled.
"""

from __future__ import annotations

import ipaddress
import socket
import struct

MARKER = b"\xff" * 16
HEADER_LEN = 19
MAX_MESSAGE_LEN = 4096
AFI_L2VPN = 25
SAFI_EVPN = 70


def _fail(message: str) -> None:
    raise ValueError(message)


def _message(kind: int, body: bytes = b"") -> bytes:
    length = HEADER_LEN + len(body)
    if length > MAX_MESSAGE_LEN:
        _fail("BGP message exceeds supported maximum length")
    return MARKER + struct.pack("!HB", length, kind) + body


def open_message(asn: int, router_id: str) -> bytes:
    if not 1 <= asn <= 65535:
        _fail("OPEN AS number must fit the two-octet AS field")
    router = ipaddress.IPv4Address(router_id).packed
    capability = struct.pack("!HBB", AFI_L2VPN, 0, SAFI_EVPN)
    optional = bytes((2, len(capability) + 2, 1, len(capability))) + capability
    return _message(1, struct.pack("!BHH4sB", 4, asn, 90, router, len(optional)) + optional)


def check_open(body: bytes, expected_as: int) -> None:
    if len(body) < 10:
        _fail("truncated BGP OPEN")
    version, asn, hold_time, _router_id, opt_len = struct.unpack("!BHH4sB", body[:10])
    if version != 4 or len(body) != 10 + opt_len or asn != expected_as:
        _fail("BGP OPEN version, length, or peer AS did not match")
    if hold_time and hold_time < 3:
        _fail("invalid BGP OPEN hold time")
    optional = body[10:]
    offset = 0
    found = False
    while offset < len(optional):
        if len(optional) - offset < 2:
            _fail("truncated BGP OPEN optional parameter")
        param_type, length = optional[offset], optional[offset + 1]
        offset += 2
        if len(optional) - offset < length:
            _fail("invalid BGP OPEN optional parameter length")
        data = optional[offset : offset + length]
        offset += length
        if param_type != 2:
            continue
        cap_offset = 0
        while cap_offset < len(data):
            if len(data) - cap_offset < 2:
                _fail("truncated BGP capability")
            code, cap_len = data[cap_offset], data[cap_offset + 1]
            cap_offset += 2
            if len(data) - cap_offset < cap_len:
                _fail("invalid BGP capability length")
            cap = data[cap_offset : cap_offset + cap_len]
            cap_offset += cap_len
            if code == 1 and cap == struct.pack("!HBB", AFI_L2VPN, 0, SAFI_EVPN):
                found = True
    if not found:
        _fail("peer OPEN did not advertise L2VPN EVPN")


def keepalive() -> bytes:
    return _message(4)


def _recv_exact(sock: socket.socket, count: int) -> bytes:
    out = bytearray()
    while len(out) < count:
        part = sock.recv(count - len(out))
        if not part:
            _fail("BGP socket closed while receiving a message")
        out.extend(part)
    return bytes(out)


def recv_message(sock: socket.socket) -> tuple[int, bytes]:
    header = _recv_exact(sock, HEADER_LEN)
    if header[:16] != MARKER:
        _fail("invalid BGP marker")
    length, kind = struct.unpack("!HB", header[16:])
    if not HEADER_LEN <= length <= MAX_MESSAGE_LEN or kind not in (1, 2, 3, 4):
        _fail("invalid BGP message length or type")
    return kind, _recv_exact(sock, length - HEADER_LEN)


def _rd(value: str) -> bytes:
    admin, separator, assigned = value.partition(":")
    if not separator or not assigned.isdigit():
        _fail("route distinguisher must use administrator:number notation")
    number = int(assigned)
    try:
        address = ipaddress.IPv4Address(admin)
    except ipaddress.AddressValueError:
        if not admin.isdigit():
            _fail("route distinguisher administrator must be an IPv4 address or ASN")
        asn = int(admin)
        if not 0 <= asn <= 65535 or not 0 <= number <= 0xFFFFFFFF:
            _fail("route distinguisher fields exceed the two-octet-AS format")
        return struct.pack("!HHI", 0, asn, number)
    if not 0 <= number <= 65535:
        _fail("IPv4 route distinguisher assigned number must fit two octets")
    return struct.pack("!H4sH", 1, address.packed, number)


def _target(value: str) -> bytes:
    admin, separator, assigned = value.partition(":")
    if not separator or not admin.isdigit() or not assigned.isdigit():
        _fail("route target must use ASN:number notation")
    asn, number = int(admin), int(assigned)
    if not 0 <= asn <= 65535 or not 0 <= number <= 0xFFFFFFFF:
        _fail("route target fields exceed the two-octet-AS format")
    return b"\x00\x02" + struct.pack("!HI", asn, number)


def _nlri(route_type: int, value: bytes) -> bytes:
    if len(value) > 255:
        _fail("EVPN NLRI is too long")
    return bytes((route_type, len(value))) + value


def _mp_reach(nlri: bytes, hop: str) -> bytes:
    next_hop = ipaddress.IPv4Address(hop).packed
    value = struct.pack("!HB", AFI_L2VPN, SAFI_EVPN) + b"\x04" + next_hop + b"\x00" + nlri
    return _attr(0x80, 14, value)


def _attr(flags: int, kind: int, value: bytes) -> bytes:
    if len(value) > 255:
        return bytes((flags | 0x10, kind)) + struct.pack("!H", len(value)) + value
    return bytes((flags, kind, len(value))) + value


def _common_attributes(target: str) -> bytes:
    attrs = _attr(0x40, 1, b"\x00") + _attr(0x40, 2, b"") + _attr(0x40, 5, struct.pack("!I", 100))
    communities = _target(target) + b"\x03\x0c\x00\x00\x00\x00\x00\x08"
    attrs += _attr(0xC0, 16, communities)
    return attrs


def mac_update(
    rd: str, target: str, mac: bytes, vni: int, hop: str, *, withdraw: bool = False
) -> bytes:
    if not isinstance(mac, bytes) or len(mac) != 6:
        _fail("MAC address must be exactly six bytes")
    if not 1 <= vni <= 0xFFFFFF:
        _fail("VNI must fit a nonzero 24-bit field")
    nlri = _nlri(
        2, _rd(rd) + bytes(10) + bytes(4) + b"\x30" + mac + b"\x00" + vni.to_bytes(3, "big")
    )
    if withdraw:
        mp = _attr(0x80, 15, struct.pack("!HB", AFI_L2VPN, SAFI_EVPN) + nlri)
        return _message(2, b"\x00\x00" + struct.pack("!H", len(mp)) + mp)
    attrs = _common_attributes(target) + _mp_reach(nlri, hop)
    return _message(2, b"\x00\x00" + struct.pack("!H", len(attrs)) + attrs)


def imet_update(rd: str, target: str, vni: int, hop: str, *, withdraw: bool = False) -> bytes:
    if not 1 <= vni <= 0xFFFFFF:
        _fail("VNI must fit a nonzero 24-bit field")
    router = ipaddress.IPv4Address(hop).packed
    nlri = _nlri(3, _rd(rd) + bytes(4) + router)
    if withdraw:
        mp = _attr(0x80, 15, struct.pack("!HB", AFI_L2VPN, SAFI_EVPN) + nlri)
        return _message(2, b"\x00\x00" + struct.pack("!H", len(mp)) + mp)
    pmsi = _attr(0xC0, 22, b"\x00\x06" + vni.to_bytes(3, "big") + router)
    attrs = _common_attributes(target) + pmsi + _mp_reach(nlri, hop)
    return _message(2, b"\x00\x00" + struct.pack("!H", len(attrs)) + attrs)


def parse_mac_update(body: bytes) -> dict[str, object]:
    """Extract and validate one announced MAC-only type-2 route."""
    if len(body) < 4 or body[:2] != b"\x00\x00":
        _fail("unsupported EVPN UPDATE withdrawn-routes section")
    attr_len = struct.unpack("!H", body[2:4])[0]
    if len(body) != 4 + attr_len:
        _fail("invalid EVPN UPDATE path-attribute length or trailing data")
    attrs: dict[int, tuple[int, bytes]] = {}
    offset = 4
    end = len(body)
    while offset < end:
        if end - offset < 3:
            _fail("truncated EVPN path attribute")
        flags, kind = body[offset], body[offset + 1]
        offset += 2
        if flags & 0x10:
            if end - offset < 2:
                _fail("truncated extended EVPN attribute length")
            length = struct.unpack("!H", body[offset : offset + 2])[0]
            offset += 2
        else:
            length = body[offset]
            offset += 1
        if end - offset < length or kind in attrs:
            _fail("invalid or duplicate EVPN path attribute")
        attrs[kind] = (flags, body[offset : offset + length])
        offset += length
    if set(attrs) != {1, 2, 5, 16, 14}:
        _fail("EVPN announcement attributes are incomplete or unexpected")
    if (
        attrs[1][1] not in {b"\x00", b"\x02"}
        or attrs[2][1]
        or attrs[5][1] != struct.pack("!I", 100)
    ):
        _fail("EVPN announcement has unexpected ORIGIN, AS_PATH, or LOCAL_PREF")
    comms = attrs[16][1]
    values = [comms[i : i + 8] for i in range(0, len(comms), 8)]
    encap = bytes.fromhex("030c000000000008")
    if len(comms) not in (16, 24) or values.count(encap) != 1:
        _fail("EVPN announcement is missing exact VXLAN encapsulation community")
    values.remove(encap)
    if len(set(values)) != len(values) or any(rt[:2] != bytes.fromhex("0002") for rt in values):
        _fail("Unexpected EVPN route target")
    targets = sorted(
        f"{int.from_bytes(rt[2:4], 'big')}:{int.from_bytes(rt[4:8], 'big')}" for rt in values
    )
    mp = attrs[14][1]
    if len(mp) < 4:
        _fail("truncated EVPN MP_REACH header")
    afi = struct.unpack("!H", mp[:2])[0]
    safi, hop_len = mp[2], mp[3]
    if afi != AFI_L2VPN or safi != SAFI_EVPN or hop_len != 4 or len(mp) < 9:
        _fail("invalid EVPN MP_REACH header")
    hop = str(ipaddress.IPv4Address(mp[4:8]))
    if mp[8] != 0 or len(mp) != 9 + 2 + 8 + 10 + 4 + 1 + 6 + 1 + 3:
        _fail("unsupported EVPN next hop or NLRI length")
    nlri = mp[9:]
    if nlri[:2] != b"\x02\x21":
        _fail("UPDATE did not carry one MAC-only type-2 route")
    route = nlri[2:]
    rd = route[:8]
    if route[8:18] != bytes(10) or route[18:22] != bytes(4) or route[22] != 48 or route[29] != 0:
        _fail("unsupported EVPN type-2 route fields")
    vni = int.from_bytes(route[30:33], "big")
    if not vni:
        _fail("EVPN VNI must be nonzero")
    rd_type = int.from_bytes(rd[:2], "big")
    if rd_type == 0:
        rd_text = f"{int.from_bytes(rd[2:4], 'big')}:{int.from_bytes(rd[4:8], 'big')}"
    elif rd_type == 1:
        rd_text = f"{ipaddress.IPv4Address(rd[2:6])}:{int.from_bytes(rd[6:8], 'big')}"
    else:
        _fail("unsupported route distinguisher type")
    return {
        "rd": rd_text,
        "targets": targets,
        "mac": route[23:29],
        "vni": vni,
        "next_hop": hop,
        "local_pref": 100,
    }
