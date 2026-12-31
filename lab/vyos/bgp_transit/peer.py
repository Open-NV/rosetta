"""Two private BGP sessions using the same wire formats as the cEOS trials."""

from __future__ import annotations

import select
import socket
import sys
import time
from contextlib import ExitStack

from lab.eos.ipv6 import peer_worker as v6
from lab.eos.peer import peer_worker as v4

INBOUND = {4: ("203.0.113.0/25", "203.0.113.128/25"), 6: (v6.ALLOWED_IN, v6.DENIED_IN)}
OUTBOUND = {4: ("198.51.100.0/25", "198.51.100.128/25"), 6: (v6.ALLOWED_OUT, v6.DENIED_OUT)}
STAGES = ("before", "advertised", "withdrawn", "restored")


class Failure(Exception):
    pass


def connect(version):
    family = socket.AF_INET if version == 4 else socket.AF_INET6
    transport = v4 if version == 4 else v6
    for _ in range(15):
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(8)
        try:
            sock.bind((transport.PEER_IP, 0))
            sock.connect((transport.EOS_IP, 179))
        except OSError:
            sock.close()
            time.sleep(1)
            continue
        try:
            # Initiate OPEN ourselves so passive peers need not speak first.
            opening = (
                v4.make_open(v4.LOCAL_AS, v4.PEER_IP)
                if version == 4
                else v6.ipv6_open(v4.LOCAL_AS, v6.PEER_ID)
            )
            sock.sendall(opening)
            kind, payload = v4.recv_message(sock)
            if kind != 1:
                raise Failure("open")
            if version == 6:
                v6.require_ipv6_open(payload)
            else:
                asn, hold, router = v4.parse_open(payload)
                if (asn, router) != (v4.REMOTE_AS, v4.EOS_IP) or 0 < hold < 30:
                    raise Failure("identity")
            sock.sendall(v4.encode_message(4))
            if v4.recv_message(sock) != (4, b""):
                raise Failure("keepalive")
            return sock
        except Exception:
            sock.close()
            raise
    raise Failure("connect")


def receive(version, message, routes, withdrawing):
    kind, payload = message
    if kind == 4 and not payload:
        return
    if kind != 2:
        raise Failure("session")
    removed, announced = (v4.parse_update if version == 4 else v6.parse_ipv6_update)(payload)
    allowed = OUTBOUND[version][0]
    if any(prefix != allowed for prefix in announced + removed):
        raise Failure("unexpected-export")
    if removed and (not withdrawing or routes != {allowed} or removed != [allowed]):
        raise Failure("unexpected-withdrawal")
    if announced and withdrawing:
        raise Failure("export-during-withdrawal")
    routes.difference_update(removed)
    routes.update(announced)


def transmit(sessions, stage):
    withdraw = stage == "withdrawn"
    for prefix in INBOUND[4]:
        data = v4.make_withdrawal(prefix) if withdraw else v4.make_update(prefix)
        sessions[4].sendall(data)
    sessions[6].sendall(v6.ipv6_update(INBOUND[6], withdraw=withdraw))


def serve(sessions):
    routes = {4: set(), 6: set()}
    expected = {version: {pair[0]} for version, pair in OUTBOUND.items()}
    empty = {4: set(), 6: set()}
    every = time.monotonic() + 8
    withdrawing = False
    pending = "before"
    deadline = time.monotonic() + 60
    while True:
        now = time.monotonic()
        if now >= every:
            for sock in sessions.values():
                sock.sendall(v4.encode_message(4))
            every = now + 8
        if pending and now > deadline:
            raise Failure("missing-" + pending)
        ready = select.select([*sessions.values(), sys.stdin], [], [], 0.4)[0]
        for version, sock in sessions.items():
            if sock in ready:
                receive(version, v4.recv_message(sock), routes[version], withdrawing)
        target = empty if withdrawing else expected
        if pending and routes == target:
            print(pending, flush=True)
            pending = None
        if sys.stdin not in ready:
            continue
        command = sys.stdin.readline().strip()
        if pending:
            raise Failure("order")
        if command in STAGES[1:]:
            transmit(sessions, command)
        elif command == "remove":
            if routes != expected or withdrawing:
                raise Failure("remove")
            withdrawing = True
        elif command == "replace":
            if routes != empty or not withdrawing:
                raise Failure("replace")
            withdrawing = False
        elif command in {"removed", "replaced"}:
            pending = command
            deadline = time.monotonic() + 45
            continue
        elif command in {"check", "finish"}:
            if routes != expected or withdrawing:
                raise Failure("export-set")
        else:
            raise Failure("command")
        print(command, flush=True)
        if command == "finish":
            return


def worker():
    step = "connect4"
    try:
        with ExitStack() as stack:
            ipv4 = stack.enter_context(connect(4))
            step = "connect6"
            ipv6 = stack.enter_context(connect(6))
            step = "updates"
            serve({4: ipv4, 6: ipv6})
    except Failure as exc:
        print("fail-" + str(exc), flush=True)
        return 1
    except Exception:
        print("fail-" + step, flush=True)
        return 1
    return 0
