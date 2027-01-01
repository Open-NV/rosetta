#!/usr/bin/env python3
"""Small UDP forwarding probe for the SONiC BGP startup lab.

Run in the router namespace as ``python3 -I traffic.py SENDER_PID PEER_PID STAGE``.
Only the peer namespace is changed, and only during the ``before`` stage, to
install the two test destinations on its loopback interface.
"""

import ctypes
import json
import os
import select
import socket
import subprocess
import sys
import time
import uuid

COUNT = 8
TIMEOUT = 1.25
TTL = 64
PORT = 39000
DESTS = {
    4: {"control": "192.0.2.102", "allowed": "203.0.113.7", "blocked": "203.0.113.135"},
    6: {"control": "2001:db8:1::2", "allowed": "2001:db8:110::7", "blocked": "2001:db8:111::7"},
}
SOURCES = {4: "192.0.2.106", 6: "2001:db8:2::2"}


def payload(stage, family, kind, seq, nonce):
    return ("sonic-bgp:%s:%d:%s:%s:%d" % (stage, family, kind, nonce, seq)).encode("ascii")


def parse_payload(data):
    try:
        tag, stage, family, kind, nonce, seq = data.decode("ascii").split(":")
        if tag != "sonic-bgp":
            return None
        return stage, int(family), kind, nonce, int(seq)
    except (UnicodeDecodeError, ValueError):
        return None


def setns(pid):
    """Join a network namespace in this (single-threaded) child process."""
    libc = ctypes.CDLL(None, use_errno=True)
    fd = os.open("/proc/%d/ns/net" % pid, os.O_RDONLY)
    try:
        if libc.setns(fd, 0x40000000) != 0:  # CLONE_NEWNET
            err = ctypes.get_errno()
            raise OSError(err, os.strerror(err))
    finally:
        os.close(fd)


def add_peer_loopback_destinations(peer_pid):
    for network in (
        "203.0.113.7/32",
        "203.0.113.135/32",
        "2001:db8:110::7/128",
        "2001:db8:111::7/128",
    ):
        subprocess.run(
            ["nsenter", "-t", str(peer_pid), "-n", "ip", "addr", "replace", network, "dev", "lo"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )


def receive(peer_pid, stage, nonce, write_fd):
    setns(peer_pid)
    if stage == "before":
        add_peer_loopback_destinations(peer_pid)

    sockets = []
    expected = {}
    counts = {str(f): {k: 0 for k in ("control", "allowed", "blocked")} for f in (4, 6)}
    seen = set()
    for family in (4, 6):
        af = socket.AF_INET if family == 4 else socket.AF_INET6
        ttlopt = (
            getattr(socket, "IP_RECVTTL", 12)
            if family == 4
            else getattr(socket, "IPV6_RECVHOPLIMIT", 51)
        )
        for kind, address in DESTS[family].items():
            sock = socket.socket(af, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.setsockopt(socket.IPPROTO_IP if family == 4 else socket.IPPROTO_IPV6, ttlopt, 1)
            sock.bind((address, PORT))
            sockets.append((sock, family, kind))
            expected[(family, kind)] = set(range(COUNT))
    os.write(write_fd, b"R")
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        ready, _, _ = select.select(
            [s for s, _, _ in sockets], [], [], max(0, deadline - time.monotonic())
        )
        if not ready:
            break
        for sock in ready:
            data, ancillary, _flags, _addr = sock.recvmsg(512, 128)
            parsed = parse_payload(data)
            if parsed is None or _flags:
                raise ValueError("Invalid datagram on isolated receiver")
            got_stage, family, kind, got_nonce, seq = parsed
            bound = next((f, k) for candidate, f, k in sockets if candidate is sock)
            key = (family, kind, seq)
            if (
                got_stage != stage
                or got_nonce != nonce
                or bound != (family, kind)
                or _addr[0] != SOURCES[family]
                or (family, kind) not in expected
                or seq not in expected[(family, kind)]
                or key in seen
            ):
                raise ValueError("Unexpected or duplicated packet")
            level = socket.IPPROTO_IP if family == 4 else socket.IPPROTO_IPV6
            opt = socket.IP_TTL if family == 4 else getattr(socket, "IPV6_HOPLIMIT", 52)
            hop = next(
                (
                    int.from_bytes(value, sys.byteorder, signed=True)
                    for lev, typ, value in ancillary
                    if lev == level and typ == opt
                ),
                None,
            )
            # A valid forwarded probe must have lost exactly one hop.
            if hop != TTL - 1:
                raise ValueError("Unexpected forwarding path")
            seen.add(key)
            counts[str(family)][kind] += 1
    for sock, _, _ in sockets:
        sock.close()
    os.write(write_fd, json.dumps(counts).encode("ascii"))
    os.close(write_fd)


def send(sender_pid, stage, nonce):
    setns(sender_pid)
    for family in (4, 6):
        af = socket.AF_INET if family == 4 else socket.AF_INET6
        for kind, destination in DESTS[family].items():
            sock = socket.socket(af, socket.SOCK_DGRAM)
            sock.bind((SOURCES[family], 0))
            if family == 4:
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, TTL)
            else:
                sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_UNICAST_HOPS, TTL)
            for seq in range(COUNT):
                sock.sendto(payload(stage, family, kind, seq, nonce), (destination, PORT))
            sock.close()


def main(argv):
    if len(argv) != 4 or argv[3] not in ("before", "advertised", "withdrawn", "restored"):
        raise SystemExit("usage: traffic.py SENDER_PID PEER_PID STAGE")
    sender_pid, peer_pid, stage = int(argv[1]), int(argv[2]), argv[3]
    nonce = uuid.uuid4().hex
    read_fd, write_fd = os.pipe()
    child = os.fork()
    if child == 0:
        os.close(read_fd)
        try:
            receive(peer_pid, stage, nonce, write_fd)
        except BaseException:
            os._exit(1)
        os._exit(0)
    os.close(write_fd)
    # Listener is bound before any probes are emitted.
    if os.read(read_fd, 1) != b"R":
        raise RuntimeError("peer listener failed to start")
    sender_child = os.fork()
    if sender_child == 0:
        try:
            send(sender_pid, stage, nonce)
        except BaseException:
            os._exit(1)
        os._exit(0)
    _, sender_status = os.waitpid(sender_child, 0)
    if sender_status != 0:
        raise RuntimeError("sender process failed")
    raw = os.read(read_fd, 4096)
    os.close(read_fd)
    _, receiver_status = os.waitpid(child, 0)
    if receiver_status != 0:
        raise RuntimeError("peer receiver process failed")
    print(raw.decode("ascii"))


if __name__ == "__main__":
    main(sys.argv)
