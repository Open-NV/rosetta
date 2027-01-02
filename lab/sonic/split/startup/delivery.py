#!/usr/bin/env python3
"""Send marked UDP probes across SONiC and report received sequence numbers.

Run in the SONiC guest with ``python3 -I delivery.py SENDER_PID PEER_PID STAGE``.
The peer namespace is only observed; this runner does not change its setup.
"""

import ctypes
import json
import os
import select
import socket
import sys
import time
import uuid

COUNT = 4
TIMEOUT = 1.25
TTL = 64
PORT = 39001
STAGES = {"before", "advertised", "withdrawn", "restored"}
DESTS = {
    4: {
        "control": "192.0.2.1",
        "allowed": "198.51.100.7",
        "denied": "198.51.100.135",
    },
    6: {
        "control": "2001:db8:12::1",
        "allowed": "2001:db8:56::7",
        "denied": "2001:db8:57::7",
    },
}
SOURCES = {4: "203.0.113.2", 6: "2001:db8:34::2"}


def payload(stage, family, kind, seq, nonce):
    return f"sonic-split:{stage}:{family}:{kind}:{nonce}:{seq}".encode("ascii")


def parse_payload(data):
    try:
        tag, stage, family, kind, nonce, seq = data.decode("ascii").split(":")
        if tag != "sonic-split":
            return None
        return stage, int(family), kind, nonce, int(seq)
    except (UnicodeDecodeError, ValueError):
        return None


def result_template():
    return {str(f): {kind: [] for kind in DESTS[f]} for f in (4, 6)}


def setns(pid):
    """Join a network namespace in this single-threaded child process."""
    libc = ctypes.CDLL(None, use_errno=True)
    fd = os.open(f"/proc/{pid}/ns/net", os.O_RDONLY)
    try:
        if libc.setns(fd, 0x40000000) != 0:  # CLONE_NEWNET
            err = ctypes.get_errno()
            raise OSError(err, os.strerror(err))
    finally:
        os.close(fd)


def receive(peer_pid, stage, nonce, write_fd):
    setns(peer_pid)
    sockets = []
    for family in (4, 6):
        af = socket.AF_INET if family == 4 else socket.AF_INET6
        for kind, address in DESTS[family].items():
            sock = socket.socket(af, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            level = socket.IPPROTO_IP if family == 4 else socket.IPPROTO_IPV6
            ttl_option = (
                getattr(socket, "IP_RECVTTL", 12)
                if family == 4
                else getattr(socket, "IPV6_RECVHOPLIMIT", 51)
            )
            sock.setsockopt(level, ttl_option, 1)
            sock.bind((address, PORT))
            sockets.append((sock, family, kind))

    received = result_template()
    expected = {(f, kind) for f in (4, 6) for kind in DESTS[f]}
    seen = set()
    os.write(write_fd, b"R")
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        ready, _, _ = select.select(
            [sock for sock, _, _ in sockets], [], [], max(0, deadline - time.monotonic())
        )
        if not ready:
            break
        for sock in ready:
            data, ancillary, flags, address = sock.recvmsg(512, 128)
            parsed = parse_payload(data)
            if parsed is None or flags:
                continue
            got_stage, family, kind, got_nonce, seq = parsed
            bound = next((f, k) for candidate, f, k in sockets if candidate is sock)
            level = socket.IPPROTO_IP if family == 4 else socket.IPPROTO_IPV6
            ttl_option = socket.IP_TTL if family == 4 else getattr(socket, "IPV6_HOPLIMIT", 52)
            hop = next(
                (
                    int.from_bytes(value, sys.byteorder, signed=True)
                    for item_level, item_type, value in ancillary
                    if item_level == level and item_type == ttl_option
                ),
                None,
            )
            key = (family, kind, seq)
            if (
                got_stage != stage
                or got_nonce != nonce
                or bound != (family, kind)
                or address[0] != SOURCES[family]
                or hop != TTL - 1
                or (family, kind) not in expected
                or not 0 <= seq < COUNT
                or key in seen
            ):
                continue
            seen.add(key)
            received[str(family)][kind].append(seq)
    for sock, _, _ in sockets:
        sock.close()
    for family in received.values():
        for sequences in family.values():
            sequences.sort()
    os.write(write_fd, json.dumps(received).encode("ascii"))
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
    if len(argv) != 4 or argv[3] not in STAGES:
        raise SystemExit("usage: delivery.py SENDER_PID PEER_PID STAGE")
    sender_pid, peer_pid, stage = int(argv[1]), int(argv[2]), argv[3]
    nonce = uuid.uuid4().hex
    read_fd, write_fd = os.pipe()
    receiver = os.fork()
    if receiver == 0:
        os.close(read_fd)
        try:
            receive(peer_pid, stage, nonce, write_fd)
        except BaseException:
            os._exit(1)
        os._exit(0)
    os.close(write_fd)
    if os.read(read_fd, 1) != b"R":
        raise RuntimeError("peer listener failed to start")
    sender = os.fork()
    if sender == 0:
        try:
            send(sender_pid, stage, nonce)
        except BaseException:
            os._exit(1)
        os._exit(0)
    _, sender_status = os.waitpid(sender, 0)
    raw = os.read(read_fd, 4096)
    os.close(read_fd)
    _, receiver_status = os.waitpid(receiver, 0)
    if sender_status != 0 or receiver_status != 0:
        raise RuntimeError("isolated packet probe process failed")
    print(raw.decode("ascii"))


if __name__ == "__main__":
    main(sys.argv)
