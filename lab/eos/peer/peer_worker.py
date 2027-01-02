#!/usr/bin/env python3
"""BGP worker intended to run only in the dedicated rosetta-peer netns."""

from __future__ import annotations

import ipaddress
import select
import socket
import struct
import sys
import time

PEER_IP = "192.0.2.102"
EOS_IP = "192.0.2.101"
LOCAL_AS = 64513
REMOTE_AS = 64512
LOCAL_PREFIX = "203.0.113.0/24"
EOS_PREFIX = "198.51.100.0/24"
MARKER = b"\xff" * 16
HEADER_LEN = 19
MAX_MESSAGE_LEN = 4096


class BgpError(RuntimeError):
    pass


def encode_message(message_type: int, payload: bytes = b"") -> bytes:
    length = HEADER_LEN + len(payload)
    if not HEADER_LEN <= length <= MAX_MESSAGE_LEN:
        raise BgpError("BGP message length is outside the supported bound")
    return MARKER + struct.pack("!HB", length, message_type) + payload


def recv_exact(sock: socket.socket, length: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < length:
        chunk = sock.recv(length - len(chunks))
        if not chunk:
            raise BgpError("BGP TCP session closed")
        chunks.extend(chunk)
    return bytes(chunks)


def recv_message(sock: socket.socket) -> tuple[int, bytes]:
    header = recv_exact(sock, HEADER_LEN)
    if header[:16] != MARKER:
        raise BgpError("invalid BGP marker")
    length, message_type = struct.unpack("!HB", header[16:])
    if not HEADER_LEN <= length <= MAX_MESSAGE_LEN:
        raise BgpError("invalid BGP message length")
    if message_type not in (1, 2, 3, 4):
        raise BgpError("unsupported BGP message type")
    return message_type, recv_exact(sock, length - HEADER_LEN)


def recv_when_ready(sock: socket.socket, timeout: float) -> tuple[int, bytes] | None:
    readable, _, _ = select.select([sock], [], [], timeout)
    if not readable:
        return None
    sock.settimeout(12)
    message = recv_message(sock)
    sock.settimeout(1)
    return message


def make_open(asn: int, router_id: str, hold_time: int = 90) -> bytes:
    if not 1 <= asn <= 65535 or not 0 <= hold_time <= 65535:
        raise BgpError("lab OPEN fields are outside supported bounds")
    payload = struct.pack("!BHH4sB", 4, asn, hold_time, ipaddress.IPv4Address(router_id).packed, 0)
    return encode_message(1, payload)


def parse_open(payload: bytes) -> tuple[int, int, str]:
    if len(payload) < 10:
        raise BgpError("truncated BGP OPEN")
    version, asn, hold_time, identifier, opt_len = struct.unpack("!BHH4sB", payload[:10])
    if version != 4 or len(payload) != 10 + opt_len:
        raise BgpError("invalid BGP OPEN version or optional parameter length")
    if hold_time not in (0,) and hold_time < 3:
        raise BgpError("invalid BGP hold time")
    return asn, hold_time, str(ipaddress.IPv4Address(identifier))


def encode_nlri(prefix: str) -> bytes:
    network = ipaddress.IPv4Network(prefix, strict=True)
    octets = (network.prefixlen + 7) // 8
    return bytes([network.prefixlen]) + network.network_address.packed[:octets]


def decode_nlri(data: bytes) -> list[str]:
    prefixes: list[str] = []
    offset = 0
    while offset < len(data):
        plen = data[offset]
        offset += 1
        if plen > 32:
            raise BgpError("unsupported non-IPv4 NLRI length")
        octets = (plen + 7) // 8
        if len(data) - offset < octets:
            raise BgpError("truncated IPv4 NLRI")
        packed = data[offset : offset + octets] + bytes(4 - octets)
        offset += octets
        address = ipaddress.IPv4Address(packed)
        prefixes.append(str(ipaddress.IPv4Network((address, plen), strict=False)))
    return prefixes


def make_update(prefix: str, asn: int = LOCAL_AS, next_hop: str = PEER_IP) -> bytes:
    attributes = b"".join(
        (
            b"\x40\x01\x01\x00",  # ORIGIN: IGP
            b"\x40\x02\x04\x02\x01" + struct.pack("!H", asn),  # AS_SEQUENCE
            b"\x40\x03\x04" + ipaddress.IPv4Address(next_hop).packed,
        )
    )
    payload = struct.pack("!H", 0) + struct.pack("!H", len(attributes)) + attributes
    return encode_message(2, payload + encode_nlri(prefix))


def make_withdrawal(prefix: str) -> bytes:
    withdrawn = encode_nlri(prefix)
    return encode_message(2, struct.pack("!H", len(withdrawn)) + withdrawn + b"\x00\x00")


def parse_update(payload: bytes) -> tuple[list[str], list[str]]:
    if len(payload) < 4:
        raise BgpError("truncated BGP UPDATE")
    withdrawn_len = struct.unpack("!H", payload[:2])[0]
    if len(payload) < 2 + withdrawn_len + 2:
        raise BgpError("invalid withdrawn-routes length")
    withdrawn = decode_nlri(payload[2 : 2 + withdrawn_len])
    attr_offset = 2 + withdrawn_len
    attr_len = struct.unpack("!H", payload[attr_offset : attr_offset + 2])[0]
    nlri_offset = attr_offset + 2 + attr_len
    if len(payload) < nlri_offset:
        raise BgpError("invalid path-attributes length")
    return withdrawn, decode_nlri(payload[nlri_offset:])


def event(name: str) -> None:
    print(f"EVENT {name}", flush=True)


def handle_message(sock: socket.socket, message: tuple[int, bytes], state: dict[str, bool]) -> None:
    kind, payload = message
    if kind == 4:
        return
    if kind == 3:
        raise BgpError("EOS sent a BGP NOTIFICATION")
    if kind != 2:
        raise BgpError("unexpected BGP message after establishment")
    withdrawn, announced = parse_update(payload)
    if EOS_PREFIX in announced:
        state["saw_eos_prefix"] = True
    if EOS_PREFIX in withdrawn:
        state["saw_eos_prefix"] = False


def wait_control(
    sock: socket.socket, expected: str, state: dict[str, bool], timeout: float
) -> None:
    deadline = time.monotonic() + timeout
    next_keepalive = time.monotonic() + 20
    while time.monotonic() < deadline:
        now = time.monotonic()
        if now >= next_keepalive:
            sock.sendall(encode_message(4))
            next_keepalive = now + 20
        readable, _, _ = select.select([sock, sys.stdin], [], [], min(1, max(0, deadline - now)))
        if sock in readable:
            message = recv_when_ready(sock, 0)
            if message is not None:
                handle_message(sock, message, state)
        if sys.stdin in readable:
            command = sys.stdin.readline().strip()
            if command == "ABORT":
                raise BgpError("orchestrator aborted the local check")
            if command == expected:
                return
            raise BgpError("unexpected local orchestration control")
    raise BgpError("local orchestration control timed out")


def establish(sock: socket.socket, *, local_as=LOCAL_AS, peer_ip=PEER_IP) -> None:
    kind, payload = recv_message(sock)
    if kind != 1:
        raise BgpError("first peer message was not an OPEN")
    remote_as, _hold, remote_id = parse_open(payload)
    if remote_as != REMOTE_AS or remote_id != EOS_IP:
        raise BgpError("BGP OPEN did not match the pinned EOS ASN and router ID")
    sock.sendall(make_open(local_as, peer_ip))
    sock.sendall(encode_message(4))
    while True:
        kind, _payload = recv_message(sock)
        if kind == 4:
            return
        if kind == 3:
            raise BgpError("EOS rejected the BGP OPEN")
        raise BgpError("unexpected BGP message before establishment")


def connect_peer(*, peer_ip=PEER_IP, eos_ip=EOS_IP) -> socket.socket:
    """Connect only inside the fixed namespace, accepting the pinned router address."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.settimeout(12)
    try:
        listener.bind((peer_ip, 179))
        listener.listen(1)
        event("peer_listener_ready")
        try:
            conn, peer = listener.accept()
        except socket.timeout:
            # EOS retry intervals can exceed this short-lived lab. Initiate the
            # same synthetic connection from the isolated end of the veth.
            conn = socket.create_connection((eos_ip, 179), timeout=12, source_address=(peer_ip, 0))
            peer = conn.getpeername()
    except (OSError, socket.timeout) as exc:
        raise BgpError("could not accept the configured local EOS peer") from exc
    finally:
        listener.close()

    if peer[0] != eos_ip:
        conn.close()
        raise BgpError("BGP TCP connection did not come from the pinned EOS address")
    conn.settimeout(12)
    return conn


def run() -> int:
    with connect_peer() as conn:
        establish(conn)
        event("bgp_established")
        conn.sendall(make_update(LOCAL_PREFIX))
        event("peer_prefix_sent")

        state = {"saw_eos_prefix": False}
        wait_control(conn, "CHECK_PEER_DONE", state, 45)
        eos_deadline = time.monotonic() + 30
        next_keepalive = time.monotonic() + 20
        while not state["saw_eos_prefix"] and time.monotonic() < eos_deadline:
            if time.monotonic() >= next_keepalive:
                conn.sendall(encode_message(4))
                next_keepalive = time.monotonic() + 20
            message = recv_when_ready(conn, 1)
            if message is not None:
                handle_message(conn, message, state)
        if not state["saw_eos_prefix"]:
            raise BgpError("EOS did not advertise the configured synthetic prefix")
        event("eos_prefix_received")

        wait_control(conn, "WITHDRAW", state, 30)
        conn.sendall(make_withdrawal(LOCAL_PREFIX))
        event("withdraw_sent")
        wait_control(conn, "FINISH", state, 30)
        event("completed")
        return 0


def main() -> int:
    try:
        return run()
    except Exception as exc:
        detail = str(exc) if isinstance(exc, BgpError) else type(exc).__name__
        print(f"ERROR {detail}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
