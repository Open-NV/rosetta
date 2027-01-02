"""Exercise the first and last usable hosts of a translated block on isolated links."""

from __future__ import annotations

import hashlib
import select
import socket
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from typing import NamedTuple

if __package__:
    from . import edge_peer as edge
    from .rip_peer import ARP
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import edge_peer as edge
    from rip_peer import ARP

LAN, WAN = edge.INSIDE, edge.OUTSIDE
REPORT = Path("/captures/subnet-nat.json")
GATEWAYS = ("192.0.2.1", edge.PUBLIC)
# Explicit independent expectations. Do not use the Rosetta rule evaluator as the oracle.
MAPPED = {"192.0.2.65": "203.0.113.129", "192.0.2.126": "203.0.113.190"}
ADJACENT = ("192.0.2.63", "192.0.2.128")
UNPUBLISHED = ("203.0.113.127", "203.0.113.192")
MACS = {
    host: bytes.fromhex("0200000000") + bytes([index])
    for index, host in enumerate((*MAPPED, *ADJACENT, edge.REMOTE), 1)
}
SILENCE = 3


class Probe(NamedTuple):
    flow: edge.Flow
    public: str

    def frame(self, routed):
        return self.flow.frame(routed, public=self.public, macs=MACS, preserve_ports=True)

    def result(self):
        if self.public in UNPUBLISHED:
            return "no-delivery"
        return edge.digest(1 - self.flow.ingress, self.frame(True))


def tcp(label, private, inbound):
    endpoints = (
        (edge.REMOTE, private, 46010, 443) if inbound else (private, edge.REMOTE, 45000, 9500)
    )
    a, b, x, y = endpoints
    reverse = (b, a, y, x)
    seq, ack = edge.X, edge.Y
    yield edge.Flow(label + "-syn", *endpoints, edge.SYN, seq)
    yield edge.Flow(label + "-syn-ack", *reverse, edge.SYN_ACK, ack, seq + 1)
    yield edge.Flow(label + "-ack", *endpoints, edge.ACK, seq + 1, ack + 1)
    request = edge.Flow(label + "-data", *endpoints, edge.DATA, seq + 1, ack + 1)
    yield request
    reply = edge.Flow(
        label + "-reply", *reverse, edge.DATA, request.ack, request.seq + len(request.payload)
    )
    yield reply
    yield edge.Flow(
        label + "-final-ack", *endpoints, edge.ACK, reply.ack, reply.seq + len(reply.payload)
    )


def probes():
    # Both hosts use the same transport ports. Reverse the order for replies.
    for private, public in MAPPED.items():
        yield Probe(edge.Flow("out-" + private, private, edge.REMOTE, 45000, 9500), public)
    for private, public in reversed(MAPPED.items()):
        yield Probe(edge.Flow("return-" + private, edge.REMOTE, private, 9500, 45000), public)
    for private in ADJACENT:
        yield Probe(edge.Flow("plain-" + private, private, edge.REMOTE, 45000, 9500), private)
    for public in UNPUBLISHED:
        # Only the incoming frame is constructed. The destination on the wire is public.
        yield Probe(edge.Flow("control-" + public, edge.REMOTE, public, 46012, 443), public)
    for private, public in MAPPED.items():
        yield Probe(edge.Flow("in-" + private, edge.REMOTE, private, 46011, 443), public)
        yield Probe(edge.Flow("server-" + private, private, edge.REMOTE, 443, 46011), public)
    for label, private, inbound in (("in", "192.0.2.65", True), ("out", "192.0.2.126", False)):
        for flow in tcp(label, private, inbound):
            yield Probe(flow, MAPPED[private])


def initial(capture):
    return {
        "schema": "opennv-c8000v-subnet-nat-v1",
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "arp_confirmed": [],
        "observed": [],
        "control_seconds": SILENCE,
        "complete": False,
    }


def replay(raw, capture):
    expected = initial(capture)
    expected.update(
        arp_confirmed=sorted(MACS),
        observed=[[p.flow.name, p.result()] for p in probes()],
        complete=True,
    )
    if not capture or len(capture) > 4096 or raw != edge.encode(expected):
        raise ValueError("Incomplete or mismatched subnet NAT evidence")
    return expected


def side_of(host):
    return WAN if host == edge.REMOTE else LAN


def arp(host, reply=False):
    side = side_of(host)
    router, mac = edge.ROUTER_MAC[side], MACS[host]
    return (
        (router if reply else b"\xff" * 6)
        + mac
        + ARP
        + (b"\0\2" if reply else b"\0\1")
        + mac
        + socket.inet_aton(host)
        + (router if reply else bytes(6))
        + socket.inet_aton(GATEWAYS[side])
    ).ljust(60, b"\0")


def send(link, data):
    if link.send(data) != len(data):
        raise OSError("Short Ethernet write")


def receive(links, seconds, confirmed):
    deadline = time.monotonic() + seconds
    while (left := deadline - time.monotonic()) > 0:
        for link in select.select(links, [], [], left)[0]:
            frame = link.recv(65536)
            side = links.index(link)
            if frame[12:20] == ARP and len(frame) >= 42:
                host = socket.inet_ntoa(frame[38:42])
                router = edge.ROUTER_MAC[side]
                if (
                    host not in MACS
                    or side_of(host) != side
                    or frame[6:12] != router
                    or frame[22:28] != router
                    or frame[28:32] != socket.inet_aton(GATEWAYS[side])
                ):
                    continue
                if frame[20:22] == b"\0\1" and frame[:6] in (MACS[host], b"\xff" * 6):
                    send(link, arp(host, True))
                if frame[20:22] == b"\0\2" and frame[:6] == frame[32:38] == MACS[host]:
                    confirmed.add(host)
            elif edge.MARKER in frame or (frame[12:14] == b"\x08\x00" and frame[23:24] == b"\x06"):
                yield side, frame


def exercise(links, report):
    confirmed = set()
    for _ in range(90):
        for host in MACS.keys() - confirmed:
            send(links[side_of(host)], arp(host))
        if next(receive(links, 1, confirmed), None) is not None:
            raise ValueError("Unexpected data during neighbor discovery")
        report["arp_confirmed"] = sorted(confirmed)
        if len(confirmed) == len(MACS):
            break
    else:
        raise ValueError("Unconfirmed subnet NAT neighbors")
    for probe in probes():
        name = probe.flow.name
        print("C8000V stage: subnet NAT " + name, flush=True)
        send(links[probe.flow.ingress], probe.frame(False))
        control = probe.public in UNPUBLISHED
        delivered = next(receive(links, SILENCE if control else 10, confirmed), None)
        if delivered is None and not control:
            raise ValueError("Missing delivery for " + name)
        actual = "no-delivery" if delivered is None else edge.digest(*delivered)
        if actual != probe.result():
            raise ValueError("Unexpected delivery or packet difference for " + name)
        report["observed"].append([name, actual])
    if next(receive(links, SILENCE, confirmed), None) is not None:
        raise ValueError("Late or duplicate subnet NAT frame")
    report["complete"] = True


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        replay(Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).read_bytes())
        return
    if len(sys.argv) != 1 or REPORT.exists():
        raise ValueError("Expected a fresh subnet NAT lab")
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
            with REPORT.open("xb") as stream:
                stream.write(edge.encode(report))


if __name__ == "__main__":
    main()
