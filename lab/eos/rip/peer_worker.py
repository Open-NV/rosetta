#!/usr/bin/env python3
"""Fixed RIPv2 peer for the private cEOS labdata0 network namespace."""

import ipaddress
import os
import select
import socket
import struct
import subprocess
import sys
import time

PEER_IP = "192.0.2.102"
EOS_IP = "192.0.2.101"
PEER_PREFIX = "203.0.113.0/24"
EOS_PREFIX = "198.51.100.1/32"
FILTERED_PREFIXES = ("203.0.113.0/25", "203.0.113.128/25")
FILTERED_EOS_PREFIXES = {"a": "198.51.100.1/32", "b": "198.51.100.2/32"}
RIP_GROUP = "224.0.0.9"
RIP_PORT = 520
INTERFACE = "labdata0"
NAMESPACE = "rosetta-peer"
HARD_TIMEOUT = 60.0
MAX_PACKET = 504


class WorkerError(RuntimeError):
    """A failure with a fixed, non-sensitive diagnostic code."""


def _fail(code: str) -> WorkerError:
    return WorkerError(code)


def rip_packet(command, routes):
    if command not in {1, 2} or len(routes) > 25:
        raise _fail("invalid_rip_packet")
    body = bytearray(struct.pack("!BBH", command, 2, 0))
    for prefix, metric in routes:
        try:
            network = ipaddress.IPv4Network(prefix, strict=True)
        except (ipaddress.AddressValueError, ipaddress.NetmaskValueError) as exc:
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


def parse_rip_packet(data):
    if not isinstance(data, bytes) or not 4 <= len(data) <= MAX_PACKET or (len(data) - 4) % 20:
        raise _fail("invalid_rip_packet")
    command, version, reserved = struct.unpack("!BBH", data[:4])
    if command not in {1, 2} or version != 2 or reserved != 0:
        raise _fail("invalid_rip_packet")
    # A normal full-table request uses AFI 0 and metric 16. The worker answers
    # it with the pinned synthetic route set for this trial.
    if command == 1:
        standard_request = bytes.fromhex("0000000000000000000000000000000000000010")
        if len(data) != 24 or data[4:] != standard_request:
            raise _fail("invalid_rip_packet")
        return command, []
    rows = []
    for offset in range(4, len(data), 20):
        family, tag, address, mask, _next_hop, metric = struct.unpack(
            "!HH4s4s4sI", data[offset : offset + 20]
        )
        if family != 2 or tag != 0 or not 1 <= metric <= 16:
            raise _fail("invalid_rip_packet")
        try:
            network = ipaddress.IPv4Network(
                (ipaddress.IPv4Address(address), str(ipaddress.IPv4Address(mask))), strict=False
            )
        except (ipaddress.AddressValueError, ipaddress.NetmaskValueError) as exc:
            raise _fail("invalid_rip_packet") from exc
        rows.append((str(network), metric))
    return command, rows


def _run_ip(*args: str) -> str:
    try:
        result = subprocess.run(
            ["ip", *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            universal_newlines=True,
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

    links = _run_ip("-o", "link", "show")
    names = set()
    peer_up = False
    for line in links.splitlines():
        fields = line.split(":", 2)
        if len(fields) != 3:
            raise _fail("interface_state_mismatch")
        name = fields[1].strip().split("@", 1)[0]
        flags = set(fields[2].strip().split(">")[0].lstrip("<").split(","))
        if (
            name
            in {
                "sit0",
                "gre0",
                "gretap0",
                "erspan0",
                "ip6tnl0",
                "ip6gre0",
                "tunl0",
                "ip_vti0",
                "ip6_vti0",
            }
            and "UP" not in flags
        ):
            continue
        names.add(name)
        if name == INTERFACE:
            peer_up = "UP" in flags
    if names != {"lo", INTERFACE} or not peer_up:
        raise _fail("interface_state_mismatch")

    addresses = _run_ip("-4", "-o", "addr", "show")
    found = {"lo": [], INTERFACE: []}
    for line in addresses.splitlines():
        fields = line.split()
        try:
            name_index = fields.index("inet") - 1
            name = fields[name_index].split("@", 1)[0]
            addr = fields[fields.index("inet") + 1]
        except (ValueError, IndexError) as exc:
            raise _fail("ip_inspection_failed") from exc
        if name not in found:
            raise _fail("interface_state_mismatch")
        found[name].append(addr)
    if found != {"lo": ["127.0.0.1/8"], INTERFACE: [f"{PEER_IP}/30"]}:
        raise _fail("address_mismatch")


def open_rip_socket() -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, INTERFACE.encode() + b"\0")
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(PEER_IP))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        membership = socket.inet_aton(RIP_GROUP) + socket.inet_aton(PEER_IP)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
        sock.bind(("0.0.0.0", RIP_PORT))
    except OSError as exc:
        sock.close()
        raise _fail("socket_setup_failed") from exc
    return sock


def event(name: str) -> None:
    print(f"EVENT {name}", flush=True)


def send_prefix(sock: socket.socket, metric: int, mode=None) -> None:
    try:
        prefixes = FILTERED_PREFIXES if mode in FILTERED_EOS_PREFIXES else (PEER_PREFIX,)
        sock.sendto(rip_packet(2, [(prefix, metric) for prefix in prefixes]), (RIP_GROUP, RIP_PORT))
    except OSError as exc:
        raise _fail("send_failed") from exc


def observe_datagram(data, source):
    if source != (EOS_IP, RIP_PORT):
        return False
    command, routes = parse_rip_packet(data)
    if command == 1:
        return False
    return any(prefix == EOS_PREFIX and metric < 16 for prefix, metric in routes)


def observe_filtered_datagram(data, source, mode: str, withdrawn: bool = False) -> bool:
    if mode not in FILTERED_EOS_PREFIXES:
        raise _fail("invalid_worker_mode")
    if source != (EOS_IP, RIP_PORT):
        return False
    command, routes = parse_rip_packet(data)
    if command == 1:
        return False
    expected = FILTERED_EOS_PREFIXES[mode]
    live_expected = False
    for prefix, metric in routes:
        if metric >= 16:
            continue
        if prefix != expected:
            raise _fail("unexpected_eos_export")
        live_expected = True
    return live_expected


def run(mode=None) -> int:
    if mode is not None and (type(mode) is not str or mode not in FILTERED_EOS_PREFIXES):
        raise _fail("invalid_worker_mode")
    verify_namespace_interface()
    try:
        sock = open_rip_socket()
    except WorkerError:
        raise
    with sock:
        deadline = time.monotonic() + HARD_TIMEOUT
        event("peer_listener_ready")
        send_prefix(sock, 1, mode)
        event("peer_prefix_sent")
        saw_export = False
        first_export_at = None
        withdrawn = False
        command_buffer = bytearray()
        next_refresh = time.monotonic() + 10

        while time.monotonic() < deadline:
            now = time.monotonic()
            if not withdrawn and now >= next_refresh:
                send_prefix(sock, 1, mode)
                next_refresh = now + 10
            readable, _, _ = select.select(
                [sock, sys.stdin], [], [], min(1.0, max(0.0, deadline - now))
            )
            if sock in readable:
                data, source = sock.recvfrom(MAX_PACKET + 1)
                observed_at = time.monotonic()
                try:
                    if mode is None:
                        verified = observe_datagram(data, source)
                    else:
                        verified = observe_filtered_datagram(data, source, mode, withdrawn)
                    command, _routes = (
                        parse_rip_packet(data) if source == (EOS_IP, RIP_PORT) else (0, [])
                    )
                except WorkerError:
                    raise
                if command == 1:
                    send_prefix(sock, 16 if withdrawn else 1, mode)
                if verified:
                    if mode is None:
                        if not saw_export:
                            saw_export = True
                            event("export_verified")
                    elif first_export_at is None:
                        first_export_at = observed_at
                    elif not saw_export and observed_at - first_export_at >= 5.0:
                        saw_export = True
                        event("export_verified")
            if sys.stdin in readable:
                chunk = os.read(sys.stdin.fileno(), 128)
                if not chunk:
                    raise _fail("control_timeout")
                command_buffer.extend(chunk)
                if len(command_buffer) > 128:
                    raise _fail("unexpected_control")
                while b"\n" in command_buffer:
                    raw, _, remaining = command_buffer.partition(b"\n")
                    command_buffer[:] = remaining
                    if raw == b"WITHDRAW" and saw_export and not withdrawn:
                        send_prefix(sock, 16, mode)
                        withdrawn = True
                        event("withdrawal_sent")
                    elif raw == b"EXIT" and withdrawn:
                        event("completed")
                        return 0
                    else:
                        raise _fail("unexpected_control")
        raise _fail("control_timeout" if withdrawn else "eos_export_not_seen")


def main() -> int:
    try:
        if len(sys.argv) == 1:
            return run()
        if len(sys.argv) == 2:
            return run(sys.argv[1])
        raise _fail("invalid_worker_mode")
    except WorkerError as exc:
        print(f"ERROR {exc}", flush=True)
        return 1
    except Exception:
        print("ERROR worker_failure", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
