"""A private two-session peer for the fixed SONiC split routing example."""

import json
import select
import sys
import time
from contextlib import ExitStack

from lab.eos.ipv6 import peer_worker as v6
from lab.eos.peer import peer_worker as v4
from lab.vyos.bgp_transit.peer import STAGES, connect

REMOTE = {4: ("198.51.100.0/25", "198.51.100.128/25"), 6: ("2001:db8:56::/64", "2001:db8:57::/64")}
LOCAL = {4: ("203.0.113.0/24", "192.0.2.0/30"), 6: ("2001:db8:34::/64", "2001:db8:12::/64")}


def send(sessions, withdraw):
    for prefix in REMOTE[4]:
        frame = (
            v4.make_withdrawal(prefix) if withdraw else v4.make_update(prefix, next_hop="192.0.2.1")
        )
        sessions[4].sendall(frame)
    sessions[6].sendall(v6.ipv6_update(REMOTE[6], withdraw=withdraw, next_hop="2001:db8:12::1"))


def update(routes, family, message):
    kind, data = message
    if kind == 4 and not data:
        return
    if kind != 2:
        raise ValueError("unexpected message")
    removed, added = (
        v4.parse_update(data) if family == 4 else v6.parse_ipv6_update(data, "2001:db8:12::2")
    )
    if not set(removed + added).issubset(LOCAL[family]):
        raise ValueError("unexpected prefix")
    routes.difference_update(removed)
    routes.update(added)


def main():
    # The worker is a separate interpreter in the peer network namespace.
    v4.PEER_IP = v6.PEER_ID = "192.0.2.1"
    v4.EOS_IP = v6.EOS_ID = "192.0.2.2"
    v6.PEER_IP, v6.EOS_IP = "2001:db8:12::1", "2001:db8:12::2"
    with ExitStack() as stack:
        sessions = {}
        for family in (4, 6):
            sessions[family] = stack.enter_context(connect(family))
            print(family, flush=True)
        routes = {4: set(), 6: set()}
        stages = iter(STAGES)
        every = time.monotonic() + 8
        while True:
            if time.monotonic() >= every:
                for conn in sessions.values():
                    conn.sendall(v4.encode_message(4))
                every = time.monotonic() + 8
            ready = select.select([sys.stdin, *sessions.values()], [], [], 0.4)[0]
            for family, conn in sessions.items():
                if conn in ready:
                    update(routes[family], family, v4.recv_message(conn))
            if sys.stdin not in ready:
                continue
            command = sys.stdin.readline().strip()
            if command == "sample":
                print(json.dumps({f: sorted(rows) for f, rows in routes.items()}), flush=True)
            elif command == "finish" and next(stages, None) is None:
                return
            elif command in STAGES and command == next(stages):
                if command != "before":
                    send(sessions, command == "withdrawn")
                print(command, flush=True)
            else:
                raise ValueError("unexpected stage")


if __name__ == "__main__":
    main()
