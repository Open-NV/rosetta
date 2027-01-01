"""Fixed two-family BGP speaker for the isolated VyOS prefix-limit trial."""

from __future__ import annotations

import select
import sys
import time

from lab.eos.ipv6 import peer_worker as v6
from lab.eos.peer import peer_worker as v4
from lab.vyos.bgp_transit import peer as transit

TIMEOUT = 30.0
COMMAND_TIMEOUT = 120.0
KEEPALIVE_INTERVAL = 8.0


class Failure(Exception):
    """A bounded, safe failure token for the trial runner."""


def _send_first_pair(sessions):
    sessions[4].sendall(v4.make_update(transit.INBOUND[4][0]))
    sessions[6].sendall(v6.ipv6_update((transit.INBOUND[6][0],)))


def _send_over(sessions, version):
    if version == 4:
        sessions[4].sendall(v4.make_update(transit.INBOUND[4][1]))
    else:
        sessions[6].sendall(v6.ipv6_update((transit.INBOUND[6][1],)))


def _empty_update(version, payload):
    if version == 4:
        return v4.parse_update(payload) == ([], [])
    return v6.parse_ipv6_update(payload) == ([], [])


def _receive_active(version, sock):
    kind, payload = v4.recv_message(sock)
    if kind == 4 and not payload:
        return
    if kind == 2 and _empty_update(version, payload):
        # VyOS may send empty EoR markers; these do not add a route.
        return
    if kind == 3:
        if len(payload) >= 2:
            raise Failure(f"unexpected-notification-{version}-{payload[0]}-{payload[1]}")
        raise Failure("unexpected-notification")
    raise Failure("session-message")


def wait_notification(sessions, version, timeout=TIMEOUT):
    """Wait for a notification on one family while maintaining its sibling."""
    deadline = time.monotonic() + timeout
    next_keepalive = time.monotonic() + KEEPALIVE_INTERVAL
    target = sessions[version]
    while time.monotonic() < deadline:
        now = time.monotonic()
        if now >= next_keepalive:
            for other_version, sock in sessions.items():
                if sock is not None:
                    sock.sendall(v4.encode_message(4))
            next_keepalive = now + KEEPALIVE_INTERVAL
        active = [
            (other_version, sock) for other_version, sock in sessions.items() if sock is not None
        ]
        ready = select.select([sock for _, sock in active], [], [], min(0.4, deadline - now))[0]
        for other_version, sock in active:
            if sock not in ready:
                continue
            kind, payload = v4.recv_message(sock)
            if sock is target:
                if kind != 3:
                    if kind == 4 and not payload:
                        continue
                    if kind == 2 and _empty_update(version, payload):
                        continue
                    raise Failure("missing-notification")
                if len(payload) < 2:
                    raise Failure("short-notification")
                return payload[0], payload[1]
            if kind == 3:
                raise Failure("sibling-notification")
            if kind == 4 and not payload:
                continue
            if kind == 2 and _empty_update(other_version, payload):
                continue
            raise Failure("sibling-session")
    raise Failure("notification-timeout")


def serve(sessions):
    """Run the fixed command protocol; no user-provided route data is accepted."""
    active = {4: sessions[4], 6: sessions[6]}
    completed = set()
    ready_seen = False
    next_keepalive = time.monotonic() + KEEPALIVE_INTERVAL
    command_deadline = time.monotonic() + COMMAND_TIMEOUT
    while True:
        now = time.monotonic()
        if now >= command_deadline:
            raise Failure("command-timeout")
        if now >= next_keepalive:
            for sock in active.values():
                if sock is not None:
                    sock.sendall(v4.encode_message(4))
            next_keepalive = now + KEEPALIVE_INTERVAL
        live = [(version, sock) for version, sock in active.items() if sock is not None]
        ready = select.select(
            [*(sock for _, sock in live), sys.stdin],
            [],
            [],
            min(0.4, command_deadline - now),
        )[0]
        for version, sock in live:
            if sock in ready:
                _receive_active(version, sock)
        if sys.stdin not in ready:
            continue
        command = sys.stdin.readline().strip()
        command_deadline = time.monotonic() + COMMAND_TIMEOUT
        if command == "at-limit" and not ready_seen:
            _send_first_pair(active)
            ready_seen = True
        elif command == "repeat" and ready_seen and "repeat" not in completed:
            _send_first_pair(active)
            completed.add("repeat")
        elif command in ("over4", "over6") and ready_seen:
            version = 4 if command == "over4" else 6
            if command in completed or active[version] is None:
                raise Failure("command-order")
            _send_over(active, version)
            code, subcode = wait_notification(active, version)
            active[version] = None
            completed.add(command)
            print(f"{command}-{code}-{subcode}", flush=True)
            continue
        elif command == "finish" and ready_seen:
            print("finish", flush=True)
            return
        else:
            raise Failure("command-order")
        print(command, flush=True)


def worker():
    """Connect both synthetic peers, then serve commands from stdin."""
    try:
        ipv4 = transit.connect(4)
        try:
            ipv6 = transit.connect(6)
        except Exception:
            ipv4.close()
            raise
        print("before", flush=True)
        try:
            serve({4: ipv4, 6: ipv6})
        finally:
            ipv4.close()
            ipv6.close()
    except Failure as exc:
        print("fail-" + str(exc), flush=True)
        return 1
    except Exception:
        print("fail-session", flush=True)
        return 1
    return 0
