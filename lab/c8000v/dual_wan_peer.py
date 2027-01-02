"""Isolated client and two WAN next hops for an IOS XE interface PAT failover trial."""

from __future__ import annotations

import hashlib
import json
import select
import socket
import struct
import sys
import time
from contextlib import ExitStack
from pathlib import Path

if __package__:
    from . import edge_peer as edge
    from .link_carrier import carrier
    from .rip_peer import ARP, checksum, datagram
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import edge_peer as edge
    from link_carrier import carrier
    from rip_peer import ARP, checksum, datagram

PRIMARY, LAN, BACKUP = range(3)
WAN = (PRIMARY, BACKUP)
ROUTER = ("198.51.100.1", "192.0.2.1", "203.0.113.1")
HOST = ("198.51.100.10", "192.0.2.21", "203.0.113.10")
MAC = tuple(bytes.fromhex("0200000000" + suffix) for suffix in ("80", "21", "81"))
NIC = tuple(bytes.fromhex("5254001234" + suffix) for suffix in ("56", "57", "58"))
SERVER = "198.18.0.10"
MARKER = b"OpenNV-dual-WAN-"
REPORT = Path("/captures/dual-wan.json")
MAX_REPORT = 12288
SCHEMA = "opennv-c8000v-dual-wan-v1"
PHASES = ("before", "failed", "restored")
WINDOW = 8


def frame(wan, session, phase, reply, public_port, *, routed, source_wan=None):
    """Model the physical link separately from the address chosen by NAT."""
    owner = wan if source_wan is None else source_wan
    if wan not in WAN or owner not in WAN or session not in range(3):
        raise ValueError("unexpected test endpoint")
    side = LAN if reply == routed else wan
    local, port = (HOST[LAN], 45000 + session) if side == LAN else (ROUTER[owner], public_port)
    source, dest, sport, dport = local, SERVER, port, 9500
    if reply:
        source, dest, sport, dport = dest, source, dport, sport
    src, dst = socket.inet_aton(source), socket.inet_aton(dest)
    payload = MARKER + f"{phase}-{session}-{'reply' if reply else 'request'}".encode("ascii")
    udp = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload
    pseudo = src + dst + struct.pack("!BBH", 0, 17, len(udp))
    udp = udp[:6] + struct.pack("!H", checksum(pseudo + udp) or 65535) + udp[8:]
    link = MAC[side] + NIC[side] if routed else NIC[side] + MAC[side]
    return link + b"\x08\x00" + datagram(src, dst, 17, udp, 63 if routed else 64, 27117)


def digest(side, data):
    # edge.digest verifies IP/UDP checksums and normalizes the IPv4 ID.
    checked = edge.digest(int(side != LAN), data)
    return hashlib.sha256(bytes([side]) + bytes.fromhex(checked)).hexdigest()


def arp(side, answer=False):
    """One ordinary ARP neighbour on each isolated Ethernet segment."""
    dest = NIC[side] if answer else b"\xff" * 6
    return (
        dest
        + MAC[side]
        + ARP
        + (b"\0\2" if answer else b"\0\1")
        + MAC[side]
        + socket.inet_aton(HOST[side])
        + (NIC[side] if answer else bytes(6))
        + socket.inet_aton(ROUTER[side])
    ).ljust(60, b"\0")


def send(sock, data):
    if sock.send(data) != len(data):
        raise OSError("short Ethernet frame write")


def receive(links, seconds, confirmed=None):
    """Handle ARP for both providers, including when the router relearns the primary."""
    until = time.monotonic() + seconds
    while (left := until - time.monotonic()) > 0:
        for sock in select.select(links, [], [], left)[0]:
            data = sock.recv(65536)
            side = links.index(sock)
            if data[12:20] == ARP:
                if (
                    data[6:12] == data[22:28] == NIC[side]
                    and data[28:32] == socket.inet_aton(ROUTER[side])
                    and data[38:42] == socket.inet_aton(HOST[side])
                ):
                    if data[20:22] == b"\0\1":
                        send(sock, arp(side, True))
                    elif (
                        confirmed is not None
                        and data[20:22] == b"\0\2"
                        and data[:6] == data[32:38] == MAC[side]
                    ):
                        confirmed.add(side)
                continue
            # Do not count ICMP errors quoting the original datagram as UDP delivery.
            if data[12:14] == b"\x08\x00" and data[23:24] == b"\x01":
                continue
            if MARKER in data or (
                data[23:24] == b"\x11"
                and (
                    socket.inet_aton(SERVER) in (data[26:30], data[30:34])
                    or socket.inet_aton(HOST[LAN]) in (data[26:30], data[30:34])
                )
            ):
                return side, data
    return None


def initial(capture):
    return {
        "schema": SCHEMA,
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "phases": [],
        "complete": False,
    }


def stage(number):
    failed = number == 1
    active = BACKUP if failed else PRIMARY
    return {
        "name": PHASES[number],
        "primary": "down" if failed else "up",
        "next_hop": HOST[active],
        "distance": 200 if failed else 1,
        "neighbors": [LAN, BACKUP] if failed else [PRIMARY, LAN, BACKUP],
        "exchanges": [],
    }


def plan(number):
    # Bracket old tuples with a new one and a second exchange on that new mapping.
    yield number, "new"
    for previous in reversed(range(number)):
        yield previous, "existing"
    yield number, "control"


def outcome(number, session, kind, side, address, port, reply):
    """Validate selection for new traffic. Retain the observed fate of each older tuple."""
    name = PHASES[number] + "-" + kind
    selected = BACKUP if number == 1 else PRIMARY
    entry = {"session": session, "kind": kind}
    if side is None:
        if kind != "existing" or address is not None or port is not None or reply:
            raise ValueError("missing new or control request")
        return dict(entry, result="no-forward", wait_seconds=WINDOW)
    if type(side) is not int or side not in WAN or address not in (ROUTER[PRIMARY], ROUTER[BACKUP]):
        raise ValueError("invalid provider or public source")
    if type(port) is not int or not 1 <= port <= 65535 or (number == 1 and side == PRIMARY):
        raise ValueError("invalid port or forwarding over failed link")
    owner = ROUTER.index(address)
    if kind != "existing" and (side != selected or owner != side or not reply):
        raise ValueError("wrong WAN, translation or missing return for new session")
    sent = frame(side, session, name, False, port, routed=True, source_wan=owner)
    entry.update(exit=side, address=address, port=port, request=digest(side, sent))
    if number == 1 and owner == PRIMARY:
        if reply:
            raise ValueError("return path on disconnected WAN")
        return dict(entry, result="return-link-down")
    if not reply:
        return dict(entry, result="no-reply", wait_seconds=WINDOW)
    back = frame(owner, session, name, True, port, routed=True)
    return dict(entry, result="returned", reply=digest(LAN, back))


def replay(raw, capture):
    if not capture or len(capture) > 4096 or len(raw) > MAX_REPORT:
        raise ValueError("invalid dual WAN evidence length")
    saved = json.loads(raw)
    want = initial(capture)
    if (
        not isinstance(saved, dict)
        or not isinstance(saved.get("phases"), list)
        or len(saved["phases"]) != 3
    ):
        raise ValueError("missing failover phase")
    for number, actual in enumerate(saved["phases"]):
        expected = stage(number)
        entries = actual.get("exchanges") if isinstance(actual, dict) else None
        if not isinstance(entries, list) or len(entries) != number + 2:
            raise ValueError("invalid exchange count")
        endpoints = {}
        for row, (session, kind) in zip(entries, plan(number)):
            if not isinstance(row, dict):
                raise ValueError("invalid exchange")
            record = outcome(
                number,
                session,
                kind,
                row.get("exit"),
                row.get("address"),
                row.get("port"),
                "reply" in row,
            )
            if "port" in record:
                endpoint = (record["address"], record["port"])
                if kind == "control" and endpoints.get(endpoint) != session:
                    raise ValueError("new translation changed during control")
                if endpoints.setdefault(endpoint, session) != session:
                    raise ValueError("simultaneous public endpoint collision")
            expected["exchanges"].append(record)
        want["phases"].append(expected)
    want["complete"] = True
    if raw != edge.encode(want):
        raise ValueError("inconsistent WAN evidence")
    return saved


def probe(links, number, session, kind):
    name = PHASES[number] + "-" + kind
    send(links[LAN], frame(PRIMARY, session, name, False, 0, routed=False))
    got = receive(links, WINDOW)
    if got is None:
        return outcome(number, session, kind, None, None, None, False)
    side, data = got
    actual = digest(side, data)
    address = socket.inet_ntoa(data[26:30])
    port = int.from_bytes(data[34:36], "big")
    if side not in WAN or address not in (ROUTER[PRIMARY], ROUTER[BACKUP]):
        raise ValueError("untranslated or misdirected request")
    owner = ROUTER.index(address)
    if actual != digest(
        side, frame(side, session, name, False, port, routed=True, source_wan=owner)
    ):
        raise ValueError("wrong forward packet")
    # Model return routing to the provider that owns the public address.
    # Never inject a reply on a disconnected link.
    got = None
    if not (number == 1 and owner == PRIMARY):
        send(links[owner], frame(owner, session, name, True, port, routed=False))
        got = receive(links, WINDOW)
    record = outcome(number, session, kind, side, address, port, got is not None)
    if got is not None and (got[0] != LAN or digest(*got) != record["reply"]):
        raise ValueError("wrong reply link, packet or restored client port")
    return record


def exercise(links, report):
    for number, phase in enumerate(PHASES):
        expected = stage(number)
        if number:
            carrier(expected["primary"])
        print(phase, flush=True)
        confirmation = (
            f"{phase} {expected['primary']} {expected['next_hop']} {expected['distance']}"
        )
        if input() != confirmation:
            raise ValueError("unconfirmed carrier or route")
        confirmed = set()
        wanted = set(expected["neighbors"])
        for _ in range(45):
            for side in wanted - confirmed:
                send(links[side], arp(side))
            if receive(links, 1, confirmed) is not None:
                raise ValueError("unexpected UDP probe before phase")
            if confirmed == wanted:
                break
        else:
            raise ValueError("missing Ethernet neighbor")
        report["phases"].append(expected)
        for session, kind in plan(number):
            record = probe(links, number, session, kind)
            expected["exchanges"].append(record)
            print(
                f"C8000V stage: {phase} {kind} {session} {record['result']}",
                file=sys.stderr,
                flush=True,
            )
        if receive(links, 3) is not None:
            raise ValueError("late or duplicate UDP delivery")
    report["complete"] = True


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        replay(Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).read_bytes())
        return
    if sys.argv[1:] != ["--observe"] or REPORT.exists():
        raise ValueError("expected fresh isolated observation")
    capture = edge.READBACK.read_bytes()
    report = initial(capture)
    with ExitStack() as stack:
        links = []
        for side in (PRIMARY, LAN, BACKUP):
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.bind((edge.LOCAL, 21701 + side))
            sock.connect((edge.LOCAL, 21711 + side))
            links.append(sock)
        try:
            exercise(links, report)
            replay(edge.encode(report), capture)
        finally:
            with REPORT.open("xb") as output:
                output.write(edge.encode(report))
    print("finished", flush=True)


if __name__ == "__main__":
    main()
