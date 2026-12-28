#!/usr/bin/env python3
"""Fixed RIPv2 peer for the private VyOS Ethernet namespace."""

from __future__ import annotations

import ipaddress
import os
import select
import socket
import struct
import subprocess
import sys
import time

VYOS_IP = "192.0.2.1"
PEER_IP = "192.0.2.2"
PERMITTED_PREFIX = "203.0.113.0/24"
PEER_DENIED_PREFIX = "198.18.0.0/24"
VYOS_CONNECTED_PREFIX = "198.51.100.0/24"
VYOS_DENIED_PREFIX = "198.19.0.0/24"
RIP_GROUP = "224.0.0.9"
RIP_PORT = 520
INTERFACE = "eth1"
NAMESPACE = "rosetta-peer"
HARD_TIMEOUT = 90.0
MAX_PACKET = 504
PERMITTED_ROUTE = (PERMITTED_PREFIX, 1)
DENIED_ROUTE = (PEER_DENIED_PREFIX, 1)


class WorkerError(RuntimeError):
    """A failure with a fixed, non-sensitive diagnostic code."""


def _fail(code: str) -> WorkerError:
    return WorkerError(code)


def event(name: str) -> None:
    if name not in {"STARTED", "EXPORT_VERIFIED", "WITHDRAWN", "DONE"}:
        raise _fail("invalid_event")
    print(name, flush=True)


def fail(code: str) -> int:
    allowed = {
        "ip_inspection_failed",
        "peer_namespace_mismatch",
        "interface_state_mismatch",
        "address_mismatch",
        "socket_setup_failed",
        "send_failed",
        "invalid_rip_packet",
        "unexpected_router_export",
        "control_timeout",
        "unexpected_control",
        "export_not_seen",
    }
    if code not in allowed:
        code = "worker_failure"
    print(f"FAIL {code}", flush=True)
    return 1


def rip_packet(command: int, routes: list[tuple[str, int]]) -> bytes:
    if command not in {1, 2} or len(routes) > 25:
        raise _fail("invalid_rip_packet")
    body = bytearray(struct.pack("!BBH", command, 2, 0))
    for prefix, metric in routes:
        try:
            network = ipaddress.IPv4Network(prefix, strict=True)
        except (ValueError, TypeError) as exc:
            raise _fail("invalid_rip_packet") from exc
        if type(metric) is not int or not 1 <= metric <= 16:
            raise _fail("invalid_rip_packet")
        body.extend(
            struct.pack(
                "!HH4s4s4sI",
                2,
                0,
                network.network_address.packed,
                network.netmask.packed,
                bytes(4),
                metric,
            )
        )
    if len(body) > MAX_PACKET:
        raise _fail("invalid_rip_packet")
    return bytes(body)


def parse_rip_packet(data: bytes) -> tuple[int, list[tuple[str, int]]]:
    if not isinstance(data, bytes) or not 4 <= len(data) <= MAX_PACKET or (len(data) - 4) % 20:
        raise _fail("invalid_rip_packet")
    command, version, reserved = struct.unpack("!BBH", data[:4])
    if command not in {1, 2} or version != 2 or reserved != 0:
        raise _fail("invalid_rip_packet")
    if command == 1:
        full_request = bytes.fromhex("0000000000000000000000000000000000000010")
        if len(data) != 24 or data[4:] != full_request:
            raise _fail("invalid_rip_packet")
        return command, []
    routes = []
    for offset in range(4, len(data), 20):
        family, tag, address, mask, next_hop, metric = struct.unpack(
            "!HH4s4s4sI", data[offset : offset + 20]
        )
        allowed_next_hops = {bytes(4), ipaddress.IPv4Address(VYOS_IP).packed}
        if family != 2 or tag != 0 or next_hop not in allowed_next_hops or not 1 <= metric <= 16:
            raise _fail("invalid_rip_packet")
        try:
            addr = ipaddress.IPv4Address(address)
            network = ipaddress.IPv4Network((addr, str(ipaddress.IPv4Address(mask))), strict=False)
        except (ValueError, TypeError) as exc:
            raise _fail("invalid_rip_packet") from exc
        if addr != network.network_address:
            raise _fail("invalid_rip_packet")
        routes.append((str(network), metric))
    return command, routes


def verify_router_export(data: bytes, source: tuple[str, int]) -> bool:
    if source != (VYOS_IP, RIP_PORT):
        return False
    command, routes = parse_rip_packet(data)
    if command == 1 or not routes:
        return False
    if len(routes) != 1 or routes[0][0] != VYOS_CONNECTED_PREFIX or routes[0][1] not in {1, 2}:
        raise _fail("unexpected_router_export")
    return True


def _run_ip(*args: str) -> str:
    try:
        result = subprocess.run(
            ["ip", *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise _fail("ip_inspection_failed") from exc
    if result.returncode:
        raise _fail("ip_inspection_failed")
    return result.stdout


def verify_namespace_interface() -> None:
    if _run_ip("netns", "identify").strip() != NAMESPACE:
        raise _fail("peer_namespace_mismatch")
    names = set()
    peer_up = False
    for line in _run_ip("-o", "link", "show").splitlines():
        fields = line.split(":", 2)
        if len(fields) != 3:
            raise _fail("interface_state_mismatch")
        name = fields[1].strip().split("@", 1)[0]
        flags = set(fields[2].strip().split(">")[0].lstrip("<").split(","))
        names.add(name)
        if name == INTERFACE:
            peer_up = "UP" in flags
    if names != {"lo", INTERFACE} or not peer_up:
        raise _fail("interface_state_mismatch")
    addresses = {}
    for line in _run_ip("-4", "-o", "addr", "show").splitlines():
        fields = line.split()
        try:
            name = fields[1].split("@", 1)[0]
            address = fields[3]
        except (IndexError, ValueError) as exc:
            raise _fail("ip_inspection_failed") from exc
        addresses.setdefault(name, []).append(address)
    if addresses != {INTERFACE: [f"{PEER_IP}/30"]}:
        raise _fail("address_mismatch")


def open_rip_socket() -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, INTERFACE.encode() + b"\0")
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(PEER_IP))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        sock.setsockopt(
            socket.IPPROTO_IP,
            socket.IP_ADD_MEMBERSHIP,
            socket.inet_aton(RIP_GROUP) + socket.inet_aton(PEER_IP),
        )
        sock.bind(("0.0.0.0", RIP_PORT))
    except OSError as exc:
        sock.close()
        raise _fail("socket_setup_failed") from exc
    return sock


def send_update(sock: socket.socket, withdrawn: bool) -> None:
    permitted_metric = 16 if withdrawn else 1
    try:
        sock.sendto(
            rip_packet(
                2,
                [(PERMITTED_PREFIX, permitted_metric), DENIED_ROUTE],
            ),
            (RIP_GROUP, RIP_PORT),
        )
    except OSError as exc:
        raise _fail("send_failed") from exc


def run() -> int:
    verify_namespace_interface()
    with open_rip_socket() as sock:
        deadline = time.monotonic() + HARD_TIMEOUT
        send_update(sock, withdrawn=False)
        event("STARTED")
        export_verified = False
        withdrawn = False
        control_buffer = bytearray()
        next_advertisement = time.monotonic() + 10
        while time.monotonic() < deadline:
            now = time.monotonic()
            if now >= next_advertisement:
                send_update(sock, withdrawn=withdrawn)
                next_advertisement = now + 10
            readable, _, _ = select.select(
                [sock, sys.stdin], [], [], min(1.0, max(0.0, deadline - now))
            )
            if sock in readable:
                data, source = sock.recvfrom(MAX_PACKET + 1)
                if source != (VYOS_IP, RIP_PORT):
                    continue
                command, _ = parse_rip_packet(data)
                if command == 1:
                    send_update(sock, withdrawn=withdrawn)
                    continue
                if verify_router_export(data, source) and not export_verified:
                    export_verified = True
                    event("EXPORT_VERIFIED")
            if sys.stdin in readable:
                chunk = os.read(sys.stdin.fileno(), 128)
                if not chunk:
                    raise _fail("control_timeout")
                control_buffer.extend(chunk)
                if len(control_buffer) > 128:
                    raise _fail("unexpected_control")
                while b"\n" in control_buffer:
                    raw, _, rest = control_buffer.partition(b"\n")
                    control_buffer[:] = rest
                    if raw == b"WITHDRAW" and export_verified and not withdrawn:
                        send_update(sock, withdrawn=True)
                        withdrawn = True
                        next_advertisement = time.monotonic() + 10
                        event("WITHDRAWN")
                    elif raw == b"EXIT" and withdrawn:
                        event("DONE")
                        return 0
                    else:
                        raise _fail("unexpected_control")
        raise _fail("control_timeout" if withdrawn else "export_not_seen")


def main() -> int:
    try:
        return run()
    except WorkerError as exc:
        return fail(str(exc))
    except Exception:
        return fail("worker_failure")


if __name__ == "__main__":
    raise SystemExit(main())
