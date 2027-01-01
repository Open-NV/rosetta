"""Monitor replies to the two fixed test advertisements without ending sibling sessions."""

from __future__ import annotations

import select
import sys
import time
from contextlib import ExitStack

from lab.eos.ipv6 import peer_worker as v6
from lab.eos.peer import peer_worker as v4
from lab.vyos.bgp_limits import peer
from lab.vyos.bgp_transit import peer as transit


def classify(version, kind, payload):
    """Report a returned lab prefix separately from an empty UPDATE or other traffic."""
    if kind == 4 and not payload:
        return "keepalive"
    if kind == 3 and len(payload) >= 2:
        return f"notification-{payload[0]}-{payload[1]}"
    if kind != 2:
        return "other"
    try:
        if version == 4:
            removed, added = v4.parse_update(payload)
        else:
            try:
                removed, added = v6.parse_ipv6_update(payload)
            except v4.BgpError:
                removed, added = v6.parse_ipv6_update(payload, expected_next_hop=v6.PEER_IP)
    except (v4.BgpError, v6.BgpError, ValueError):
        return "unparsed"
    if not added and not removed:
        return "empty"
    if not removed and added == [transit.INBOUND[version][0]]:
        return "returned"
    return "other"


def serve(sessions):
    expected = iter(("at-limit", "repeat", "finish"))
    print("before", flush=True)
    events = {4: [], 6: []}
    ping = time.monotonic() + 8
    end = time.monotonic() + 120
    while time.monotonic() < end:
        if time.monotonic() >= ping:
            for sock in sessions.values():
                sock.sendall(v4.encode_message(4))
            ping = time.monotonic() + 8
        ready = select.select([*sessions.values(), sys.stdin], [], [], 0.4)[0]
        for version, sock in list(sessions.items()):
            if sock in ready:
                try:
                    event = classify(version, *v4.recv_message(sock))
                except (OSError, v4.BgpError):
                    event = "closed"
                if event != "keepalive":
                    events[version].append(event)
                    if len(events[version]) > 12:
                        raise peer.Failure("event-limit")
                if event == "closed" or event.startswith("notification-"):
                    del sessions[version]
        if sys.stdin not in ready:
            continue
        command = sys.stdin.readline().strip()
        if command != next(expected):
            raise peer.Failure("command-order")
        if command == "finish":
            for version in (4, 6):
                print(f"replies-{version}-" + (",".join(events[version]) or "none"), flush=True)
            print("finish", flush=True)
            return
        if 4 in sessions:
            sessions[4].sendall(v4.make_update(transit.INBOUND[4][0]))
        if 6 in sessions:
            sessions[6].sendall(v6.ipv6_update((transit.INBOUND[6][0],)))
        print(command, flush=True)
    raise peer.Failure("timeout")


def worker():
    try:
        with ExitStack() as stack:
            sessions = {v: stack.enter_context(transit.connect(v)) for v in (4, 6)}
            serve(sessions)
    except Exception:
        print("fail-session", flush=True)
        return 1
    return 0
