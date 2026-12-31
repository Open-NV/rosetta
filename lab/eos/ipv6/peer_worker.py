"""IPv6 unicast MP-BGP experiment appended to the isolated peer transport codec."""

from typing import TYPE_CHECKING

# The EOS runner prepends its transport to a standalone script. The VyOS
# guest imports this module directly from the reviewed read-only archive.
if TYPE_CHECKING or globals().get("__package__") == "lab.eos.ipv6":
    import ipaddress
    import select
    import socket
    import struct
    import sys
    import time

    from lab.eos.peer.peer_worker import (
        LOCAL_AS,
        REMOTE_AS,
        BgpError,
        encode_message,
        event,
        parse_open,
        recv_message,
    )

EOS_IP = "2001:db8:1::1"
PEER_IP = "2001:db8:1::2"
EOS_ID = "192.0.2.101"
PEER_ID = "192.0.2.102"
ALLOWED_IN = "2001:db8:110::/64"
DENIED_IN = "2001:db8:111::/64"
ALLOWED_OUT = "2001:db8:210::/64"
DENIED_OUT = "2001:db8:211::/64"
IPV6_UNICAST = b"\x00\x02\x01"
IPV6_CAPABILITY = b"\x00\x02\x00\x01"


def ipv6_open(asn, router_id):
    capabilities = b"\x02\x06\x01\x04" + IPV6_CAPABILITY
    return encode_message(
        1,
        struct.pack(
            "!BHH4sB", 4, asn, 90, ipaddress.IPv4Address(router_id).packed, len(capabilities)
        )
        + capabilities,
    )


def tlvs(data):
    while data:
        if len(data) < 2 or len(data) < 2 + data[1]:
            raise BgpError("truncated BGP capability")
        kind, length = data[:2]
        yield kind, data[2 : 2 + length]
        data = data[2 + length :]


def require_ipv6_open(payload):
    asn, hold, router_id = parse_open(payload)
    if (asn, router_id) != (REMOTE_AS, EOS_ID):
        raise BgpError("BGP OPEN did not match the pinned EOS ASN and router ID")
    capabilities = [
        capability for kind, value in tlvs(payload[10:]) if kind == 2 for capability in tlvs(value)
    ]
    if (1, IPV6_CAPABILITY) not in capabilities:
        raise BgpError("OPEN lacked IPv6 unicast capability")
    if hold and hold < 30:
        raise BgpError("negotiated hold time was below the lab keepalive bound")


def ipv6_nlri(prefixes):
    result = bytearray()
    for prefix in prefixes:
        network = ipaddress.IPv6Network(prefix, strict=True)
        result.extend(bytes([network.prefixlen]))
        result.extend(network.network_address.packed[: (network.prefixlen + 7) // 8])
    return bytes(result)


def decode_ipv6_nlri(data):
    result = []
    while data:
        length = data[0]
        size = (length + 7) // 8
        if length > 128 or len(data) <= size:
            raise BgpError("invalid IPv6 NLRI length")
        address = ipaddress.IPv6Address(data[1 : 1 + size] + bytes(16 - size))
        result.append(str(ipaddress.IPv6Network((address, length), strict=False)))
        data = data[1 + size :]
    return result


def attribute(flags, kind, value):
    if len(value) > 255:
        return bytes([flags | 0x10, kind]) + struct.pack("!H", len(value)) + value
    return bytes([flags, kind, len(value)]) + value


def ipv6_update(prefixes, *, withdraw=False, next_hop=PEER_IP):
    if withdraw:
        attrs = attribute(0x80, 15, IPV6_UNICAST + ipv6_nlri(prefixes))
    else:
        attrs = b"".join(
            (
                attribute(0x40, 1, b"\x00"),
                attribute(0x40, 2, b"\x02\x01" + struct.pack("!H", LOCAL_AS)),
                attribute(
                    0x80,
                    14,
                    IPV6_UNICAST
                    + b"\x10"
                    + ipaddress.IPv6Address(next_hop).packed
                    + b"\x00"
                    + ipv6_nlri(prefixes),
                ),
            )
        )
    return encode_message(2, b"\x00\x00" + struct.pack("!H", len(attrs)) + attrs)


def parse_ipv6_update(payload, expected_next_hop=EOS_IP):
    if len(payload) < 4 or payload[:2] != b"\x00\x00":
        raise BgpError("unexpected IPv4 withdrawn routes")
    length = struct.unpack("!H", payload[2:4])[0]
    if len(payload) != length + 4:
        raise BgpError("invalid path attributes or unexpected IPv4 NLRI")
    attrs = payload[4:]
    announced, withdrawn = [], []
    seen = set()
    while attrs:
        if len(attrs) < 3:
            raise BgpError("truncated BGP path attribute")
        flags, kind = attrs[:2]
        offset = 4 if flags & 0x10 else 3
        if len(attrs) < offset:
            raise BgpError("truncated BGP path attribute length")
        size = int.from_bytes(attrs[2:offset], "big")
        if len(attrs) < offset + size or kind in seen:
            raise BgpError("truncated or duplicate BGP path attribute")
        seen.add(kind)
        value, attrs = attrs[offset : offset + size], attrs[offset + size :]
        if kind not in (14, 15):
            continue
        if not flags & 0x80 or flags & 0x40 or value[:3] != IPV6_UNICAST:
            raise BgpError("unexpected multiprotocol family or attribute flags")
        if kind == 15:
            withdrawn = decode_ipv6_nlri(value[3:])
        else:
            if len(value) < 5 or value[3] not in (16, 32):
                raise BgpError("invalid IPv6 next-hop length")
            hop_size = value[3]
            if len(value) < 5 + hop_size:
                raise BgpError("truncated IPv6 next hop")
            if str(ipaddress.IPv6Address(value[4:20])) != expected_next_hop:
                raise BgpError("unexpected IPv6 next hop")
            if hop_size == 32 and not ipaddress.IPv6Address(value[20:36]).is_link_local:
                raise BgpError("invalid secondary link-local next hop")
            announced = decode_ipv6_nlri(value[5 + hop_size :])
    if announced and not {1, 2}.issubset(seen):
        raise BgpError("IPv6 advertisement missing mandatory path attributes")
    return withdrawn, announced


def ipv6_establish(sock):
    kind, payload = recv_message(sock)
    if kind != 1:
        raise BgpError("first peer message was not an OPEN")
    require_ipv6_open(payload)
    sock.sendall(ipv6_open(LOCAL_AS, PEER_ID))
    sock.sendall(encode_message(4))
    kind, payload = recv_message(sock)
    if kind != 4 or payload:
        raise BgpError("EOS rejected the BGP OPEN")


class ExportState:
    def __init__(self):
        self.routes = set()
        self.announced = set()
        self.withdrawn = set()
        self.withdrawal_enabled = False

    def update(self, kind, payload):
        if kind == 4 and not payload:
            return
        if kind != 2:
            raise BgpError("unexpected BGP message during IPv6 qualification")
        withdrawn, announced = parse_ipv6_update(payload)
        if withdrawn and not self.withdrawal_enabled:
            raise BgpError("unexpected IPv6 withdrawal before EOS network removal")
        if set(withdrawn) - {ALLOWED_OUT}:
            raise BgpError("unexpected withdrawn IPv6 prefix")
        if announced and (self.withdrawn or withdrawn):
            raise BgpError("IPv6 export reappeared after withdrawal")
        self.routes.difference_update(withdrawn)
        self.routes.update(announced)
        self.announced.update(announced)
        self.withdrawn.update(withdrawn)
        if self.announced - {ALLOWED_OUT}:
            raise BgpError("outbound IPv6 prefix violated the allowlist")

    def initial_ok(self):
        return self.routes == self.announced == {ALLOWED_OUT} and not self.withdrawn

    def authorize_withdrawal(self):
        if self.withdrawal_enabled or not self.initial_ok():
            raise BgpError("outbound IPv6 prefix was not retained before EOS network removal")
        self.withdrawal_enabled = True

    def withdrawal_ok(self):
        return (
            self.withdrawal_enabled
            and self.announced == self.withdrawn == {ALLOWED_OUT}
            and not self.routes
        )


def observe(sock, state, timeout, command=None):
    deadline = time.monotonic() + timeout
    next_keepalive = time.monotonic() + 10
    while time.monotonic() < deadline:
        now = time.monotonic()
        if now >= next_keepalive:
            sock.sendall(encode_message(4))
            next_keepalive = now + 10
        channels = [sock, sys.stdin] if command else [sock]
        ready, _, _ = select.select(channels, [], [], min(0.5, max(0, deadline - now)))
        if sock in ready:
            state.update(*recv_message(sock))
        if command and sys.stdin in ready:
            if sys.stdin.readline().strip() != command:
                raise BgpError("unexpected IPv6 orchestration control")
            return
    if command:
        raise BgpError("IPv6 orchestration control timed out")


def run_ipv6_peer():
    listener = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
    listener.settimeout(12)
    try:
        listener.bind((PEER_IP, 179))
        listener.listen(1)
        event("peer_listener_ready")
        try:
            conn, peer = listener.accept()
        except socket.timeout:
            conn = socket.create_connection((EOS_IP, 179), timeout=12, source_address=(PEER_IP, 0))
            peer = conn.getpeername()
    except OSError as exc:
        raise BgpError("could not accept the configured local EOS peer") from exc
    finally:
        listener.close()
    with conn:
        conn.settimeout(12)
        if peer[0] != EOS_IP:
            raise BgpError("BGP connection did not come from the pinned EOS address")
        ipv6_establish(conn)
        event("ipv6_unicast_established")
        conn.sendall(ipv6_update([ALLOWED_IN, DENIED_IN]))
        event("peer_prefixes_sent")
        state = ExportState()
        observe(conn, state, 40, "CHECK_EXPORT")
        observe(conn, state, 5)
        if not state.initial_ok():
            raise BgpError("outbound IPv6 prefix set did not match the exact allowlist")
        event("export_policy_verified")
        observe(conn, state, 30, "WITHDRAW_INBOUND")
        if not state.initial_ok():
            raise BgpError("outbound IPv6 prefix disappeared before withdrawal")
        conn.sendall(ipv6_update([ALLOWED_IN, DENIED_IN], withdraw=True))
        event("withdraw_sent")
        observe(conn, state, 65, "CHECK_PRE_REMOVAL")
        observe(conn, state, 3)
        state.authorize_withdrawal()
        event("export_retained_before_removal")
        observe(conn, state, 45, "CHECK_OUTBOUND_WITHDRAWAL")
        deadline = time.monotonic() + 20
        while not state.withdrawal_ok() and time.monotonic() < deadline:
            observe(conn, state, 1)
        observe(conn, state, 3)
        if not state.withdrawal_ok():
            raise BgpError("missing EOS IPv6 MP_UNREACH withdrawal")
        event("export_withdrawal_verified")
        observe(conn, state, 15, "FINISH")
        if not state.withdrawal_ok():
            raise BgpError("outbound IPv6 withdrawal state changed")
        event("completed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(run_ipv6_peer())
    except Exception as exc:
        detail = str(exc) if isinstance(exc, BgpError) else type(exc).__name__
        print(f"ERROR {detail}", file=sys.stderr, flush=True)
        raise SystemExit(1)
