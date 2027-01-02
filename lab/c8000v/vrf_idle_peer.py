"""Compare two overlapping UDP clients while only one keeps sending traffic."""

from __future__ import annotations

import hashlib
import json
import socket
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from typing import NamedTuple

if __package__:
    from . import vrf_pat_peer as trunk
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import vrf_pat_peer as trunk

edge = trunk.edge
LAN, WAN, MAC = trunk.LAN, trunk.WAN, trunk.MAC
REPORT = Path("/captures/vrf-idle.json")
SCHEMA = "opennv-c8000v-vrf-idle-v1"
MAX_REPORT = 16384
QUIET = 3


class Step(NamedTuple):
    phase: str
    vlan: int
    reply: bool
    delay: int = 0
    silent: bool = False


def schedule():
    yield Step("open", 10, False)
    yield Step("open", 20, False)
    yield Step("open", 20, True)
    yield Step("open", 10, True)
    yield Step("early", 10, True, 5)
    # Leave BLUE untouched for three configured UDP timeout intervals.
    # Each GREEN request and reply must retain its original public port.
    for i in range(1, 13):
        yield Step(f"active-{i}", 20, False, 15)
        yield Step(f"active-{i}", 20, True)
    for i in (1, 2):
        yield Step(f"stale-{i}", 10, True, silent=True)
        yield Step(f"control-{i}", 20, True)
    yield Step("resume", 10, False)
    yield Step("resume", 20, True)
    yield Step("resume", 10, True)


STEPS = tuple(schedule())


def frame(vlan, reply, port, phase, *, routed):
    return trunk.frame(vlan, reply, port, routed=routed, phase=phase)


def initial(capture):
    return {
        "schema": SCHEMA,
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "arp_confirmed": [],
        "ports": [],
        "events": [],
        "complete": False,
    }


def port_for(step, ports):
    if step.vlan == 20:
        return ports[1]
    return ports[2] if step.phase == "resume" else ports[0]


def packet(step, port, routed):
    return frame(step.vlan, step.reply, port, step.phase, routed=routed)


def event(step, sent, ended, wire, received):
    return [
        step.phase,
        step.vlan,
        "reply" if step.reply else "request",
        sent,
        ended,
        hashlib.sha256(wire).hexdigest(),
        received,
    ]


def replay(raw, capture):
    """Rebuild every expected frame. Require the original order and measured quiet periods."""
    if not capture or len(capture) > 4096 or len(raw) > MAX_REPORT:
        raise ValueError("invalid idle evidence length")
    report = json.loads(raw)
    if not isinstance(report, dict):
        raise ValueError("invalid idle report")
    ports, events = report.get("ports"), report.get("events")
    if (
        not isinstance(ports, list)
        or len(ports) != 3
        or not all(type(p) is int and 1 <= p <= 65535 for p in ports)
        or ports[1] in (ports[0], ports[2])
        or not isinstance(events, list)
        or len(events) != len(STEPS)
    ):
        raise ValueError("invalid public endpoints or missing idle checks")
    expected = initial(capture)
    expected.update(ports=ports, arp_confirmed=[0, 10, 20], complete=True)
    last = 0
    for step, row in zip(STEPS, events):
        if not isinstance(row, list) or len(row) != 7:
            raise ValueError("invalid idle event")
        sent, ended = row[3:5]
        if (
            type(sent) is not int
            or type(ended) is not int
            or not step.delay * 1000 <= sent - last <= step.delay * 1000 + 5000
            or not 0 <= ended - sent <= 13000
            or (step.silent and ended - sent < QUIET * 1000)
        ):
            raise ValueError("invalid elapsed time or observation window")
        last = ended
        port = port_for(step, ports)
        received = (
            None
            if step.silent
            else trunk.digest(LAN if step.reply else WAN, packet(step, port, True))
        )
        expected["events"].append(event(step, sent, ended, packet(step, port, False), received))
    quiet = report.get("final_quiet_ms")
    if type(quiet) is not int or not QUIET * 1000 <= quiet <= 8000:
        raise ValueError("missing final silence check")
    expected["final_quiet_ms"] = quiet
    if raw != edge.encode(expected):
        raise ValueError("incomplete or inconsistent idle evidence")
    return report


def unrelated_udp(data, ports):
    """Exclude only other UDP traffic on the isolated links, never a damaged test reply."""
    if edge.MARKER in data:
        return False
    offset = 18 if data[12:14] == b"\x81\x00" else 14
    ip = data[offset:]
    if (
        data[offset - 2 : offset] != b"\x08\x00"
        or len(ip) < 28
        or ip[0] != 0x45
        or ip[9] != 17
        or int.from_bytes(ip[6:8], "big") & 0x3FFF
        or not 28 <= int.from_bytes(ip[2:4], "big") <= len(ip)
        or int.from_bytes(ip[24:26], "big") + 20 != int.from_bytes(ip[2:4], "big")
    ):
        return False
    udp = ip[20 : int.from_bytes(ip[2:4], "big")]
    pseudo = ip[12:20] + b"\0\x11" + udp[4:6]
    if edge.checksum(ip[:20]) or (udp[6:8] != b"\0\0" and edge.checksum(pseudo + udp)):
        return False
    addresses = {socket.inet_aton(trunk.CLIENT), socket.inet_aton(edge.REMOTE)}
    services = {45000, 9500, *ports}
    return (
        ip[12:16] not in addresses
        and ip[16:20] not in addresses
        and int.from_bytes(ip[20:22], "big") not in services
        and int.from_bytes(ip[22:24], "big") not in services
    )


def exercise(links, report):
    confirmed = set()
    other_udp = 0

    def receive(seconds):
        nonlocal other_udp
        # Keep the original deadline across unrelated frames.
        for side, data in trunk.receive(links, seconds, confirmed, all_udp=True):
            if not unrelated_udp(data, report["ports"]):
                return side, data
            other_udp += 1
        return None

    def quiet(seconds):
        if receive(seconds) is not None:
            raise ValueError("unexpected UDP packet between probes")

    for _ in range(90):
        for vlan in {0, 10, 20} - confirmed:
            trunk.send(links[LAN if vlan else WAN], trunk.arp(vlan))
        quiet(1)
        report["arp_confirmed"] = sorted(confirmed)
        if len(confirmed) == 3:
            break
    else:
        raise ValueError("missing tagged LAN or WAN ARP response")

    start = time.monotonic_ns()

    def elapsed():
        return (time.monotonic_ns() - start) // 1_000_000

    ports = report["ports"]
    for step in STEPS:
        print(f"C8000V stage: UDP VLAN {step.vlan} {step.phase}", flush=True)
        if step.delay:
            quiet(step.delay)
        learn = not step.reply and step.phase in ("open", "resume")
        port = 0 if learn else port_for(step, ports)
        wire = packet(step, port, False)
        sent = elapsed()
        trunk.send(links[WAN if step.reply else LAN], wire)
        got = receive(QUIET if step.silent else 12)
        ended = elapsed()
        actual = trunk.digest(*got) if got is not None else None
        report["events"].append(event(step, sent, ended, wire, actual))
        if step.silent:
            if got is not None:
                raise ValueError("delivery to an idle public port")
            continue
        if got is None:
            raise ValueError("missing NAT control or translated packet")
        side, data = got
        if learn:
            if side != WAN:
                raise ValueError("unexpected public link")
            port = int.from_bytes(data[34:36], "big")
            if not port or (ports and port == ports[-1]):
                raise ValueError("invalid or conflicting public port")
            ports.append(port)
        if actual != trunk.digest(LAN if step.reply else WAN, packet(step, port, True)):
            raise ValueError("wrong UDP translation, tag, phase or public port")
    before = elapsed()
    quiet(QUIET)
    report["final_quiet_ms"] = elapsed() - before
    print(f"C8000V stage: other UDP packets outside test flows {other_udp}", flush=True)
    report["complete"] = True


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        replay(Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).read_bytes())
        return
    if len(sys.argv) != 1 or REPORT.exists():
        raise ValueError("use a fresh isolated lab")
    capture = edge.READBACK.read_bytes()
    report = initial(capture)
    with ExitStack() as stack:
        links = []
        for side in (LAN, WAN):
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


if __name__ == "__main__":
    main()
