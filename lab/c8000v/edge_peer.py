"""Fixed NAT44 exchanges on the two private Ethernet links of an isolated C8000V."""

from __future__ import annotations

import hashlib
import json
import re
import select
import socket
import struct
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from typing import NamedTuple

if __package__:
    from .acl6_peer import LOCAL, ROUTER_MAC
    from .rip_peer import checksum, datagram
else:
    # The isolated runner invokes this module with python3 -I.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from acl6_peer import LOCAL, ROUTER_MAC
    from rip_peer import checksum, datagram

SCHEMA = "opennv-c8000v-nat-v1"
REPORT = Path("/captures/edge-traffic.json")
READBACK = Path("/captures/c8000v-readback-verified.txt")
PUBLIC, REMOTE = "198.51.100.1", "198.51.100.10"
CLIENTS = ("192.0.2.21", "192.0.2.22")
TCP_HOST, UDP_HOST = "192.0.2.10", "192.0.2.11"
HOST_MAC = {
    ip: bytes.fromhex("0200000000" + suffix)
    for ip, suffix in zip((*CLIENTS, TCP_HOST, UDP_HOST, REMOTE), ("21", "22", "10", "11", "80"))
}
INSIDE, OUTSIDE = 0, 1
MARKER = b"OpenNV-edge-"
SYN, SYN_ACK, ACK, DATA = 2, 18, 16, 24
X, Y = 112001, 228001


class Flow(NamedTuple):
    """A single expected datagram before and after crossing the router."""

    name: str
    source: str
    destination: str
    sport: int
    dport: int
    flags: int = 0
    seq: int = 0
    ack: int = 0

    @property
    def ingress(self):
        return OUTSIDE if self.source == REMOTE else INSIDE

    @property
    def payload(self):
        if self.flags and self.flags != DATA:
            return b""
        return MARKER + self.name.encode("ascii")

    def frame(self, routed=False, *, public=PUBLIC, macs=HOST_MAC, preserve_ports=False):
        src, dst, sport, dport = self.source, self.destination, self.sport, self.dport
        incoming = self.ingress
        # The remote peer sees the selected public address, from an
        # interface or a pool, independent of which end initiated.
        if incoming == INSIDE:
            if routed:
                src = public
            elif not preserve_ports:
                sport = 45000 if self.source in CLIENTS else 443
        elif routed:
            if not preserve_ports:
                dport = 45000 if dst in CLIENTS else 443
        else:
            dst = public

        src_ip, dst_ip = socket.inet_aton(src), socket.inet_aton(dst)
        if self.flags:
            proto, offset = 6, 16
            segment = struct.pack(
                "!HHIIHHHH", sport, dport, self.seq, self.ack, 0x5000 | self.flags, 4096, 0, 0
            )
        else:
            proto, offset = 17, 6
            segment = struct.pack("!HHHH", sport, dport, 8 + len(self.payload), 0)
        segment += self.payload
        pseudo = src_ip + dst_ip + struct.pack("!BBH", 0, proto, len(segment))
        check = struct.pack("!H", checksum(pseudo + segment) or 65535)
        segment = segment[:offset] + check + segment[offset + 2 :]
        packet = datagram(src_ip, dst_ip, proto, segment, 63 if routed else 64, 27117)
        if routed:
            link = macs[self.destination] + ROUTER_MAC[1 - incoming]
        else:
            link = ROUTER_MAC[incoming] + macs[self.source]
        return (link + b"\x08\x00" + packet).ljust(60, b"\0")


def exchanges(ports):
    # Read the allocated ports lazily so live replies use the values observed
    # for both outstanding requests. The replay supplies the saved pair.
    yield Flow("client-a", CLIENTS[0], REMOTE, ports[0], 9500)
    yield Flow("client-b", CLIENTS[1], REMOTE, ports[1], 9500)
    yield Flow("reply-b", REMOTE, CLIENTS[1], 9500, ports[1])
    yield Flow("reply-a", REMOTE, CLIENTS[0], 9500, ports[0])
    yield Flow("udp-in", REMOTE, UDP_HOST, 46011, 8443)
    yield Flow("udp-out", UDP_HOST, REMOTE, 8443, 46011)
    client = (REMOTE, TCP_HOST, 46010, 8443)
    server = (TCP_HOST, REMOTE, 8443, 46010)
    yield Flow("tcp-syn", *client, SYN, X)
    yield Flow("tcp-syn-ack", *server, SYN_ACK, Y, X + 1)
    yield Flow("tcp-ack", *client, ACK, X + 1, Y + 1)
    request = Flow("tcp-data", *client, DATA, X + 1, Y + 1)
    yield request
    response = Flow("tcp-response", *server, DATA, Y + 1, X + 1 + len(request.payload))
    yield response
    yield Flow("tcp-final-ack", *client, ACK, response.ack, response.seq + len(response.payload))
    yield Flow("udp-control", REMOTE, UDP_HOST, 46012, 8444)
    yield Flow("udp-after-control", REMOTE, UDP_HOST, 46011, 8443)


def digest(port, frame):
    """Validate IP framing and checksums, then ignore only IP ID and link padding."""
    size = int.from_bytes(frame[16:18], "big")
    packet = frame[14 : 14 + size]
    if (
        port not in (INSIDE, OUTSIDE)
        or frame[12:15] != b"\x08\x00\x45"
        or len(packet) != size
        or size < 28
        or checksum(packet[:20])
        or packet[8] != 63
        or packet[9] not in (6, 17)
        or packet[6:8] != b"\0\0"
        or checksum(packet[12:20] + struct.pack("!BBH", 0, packet[9], size - 20) + packet[20:])
    ):
        raise ValueError("invalid routed datagram")
    # The expected digest also binds the Ethernet endpoints, transport
    # checksum, TCP sequence and acknowledgment, ports and exact test marker.
    data = bytes([port]) + frame[:18] + packet[6:10] + packet[12:]
    return hashlib.sha256(data).hexdigest()


def expected_digests(ports):
    return [
        digest(1 - flow.ingress, flow.frame(True))
        for flow in exchanges(ports)
        if flow.name != "udp-control"
    ]


def verify(report, expected_digest=None):
    fields = {"schema", "readback_sha256", "ports", "steps", "observed", "unexpected"}
    if not isinstance(report, dict) or set(report) != fields or report["schema"] != SCHEMA:
        raise ValueError("unexpected traffic report")
    fingerprint = report["readback_sha256"]
    ports = report["ports"]
    if (
        not isinstance(fingerprint, str)
        or not re.fullmatch(r"[0-9a-f]{64}", fingerprint)
        or (expected_digest is not None and fingerprint != expected_digest)
        or not isinstance(ports, list)
        or len(ports) != 2
        or not all(type(p) is int and 1 <= p <= 65535 and p != 8443 for p in ports)
        or ports[0] == ports[1]
        or type(report["unexpected"]) is not int
        or report["unexpected"] != 0
        or report["steps"] != [flow.name for flow in exchanges(ports)]
        or report["observed"] != expected_digests(ports)
    ):
        raise ValueError("incomplete or inconsistent NAT observations")


def relevant(frame):
    """Ignore routing chatter, ARP and ICMP, never an out-of-order test exchange."""
    if frame[12:15] != b"\x08\x00\x45" or len(frame) < 42:
        return False
    if frame[23] == 17:
        return frame[42:].startswith(MARKER)
    if frame[23] == 6:
        return 46010 in struct.unpack("!HH", frame[34:38])
    return False


def receive(links, seconds):
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        for link in select.select(links, [], [], left)[0]:
            frame = link.recv(65536)
            if relevant(frame):
                yield links.index(link), frame


def send(links, flow):
    frame = flow.frame()
    if links[flow.ingress].send(frame) != len(frame):
        raise OSError("partial Ethernet write")


def warm(links):
    # Fixed neighbors are installed by the isolated lab after config readback.
    # Warm traffic is distinguishable from every measured packet.
    for _ in range(75):
        send(links, Flow("warm", REMOTE, UDP_HOST, 46099, 8443))
        for port, frame in receive(links, 1):
            if digest(port, frame) == digest(
                INSIDE, Flow("warm", REMOTE, UDP_HOST, 46099, 8443).frame(True)
            ):
                list(receive(links, 1))
                return
    raise ValueError("static translation did not become ready")


def exercise(links, report):
    warm(links)
    for i, flow in enumerate(exchanges(report["ports"])):
        print("C8000V stage: NAT " + flow.name, flush=True)
        send(links, flow)
        if flow.name == "udp-control":
            # Port 8444 has no inbound rule. An ICMP error is not delivery.
            if any(receive(links, 3)):
                report["unexpected"] += 1
                raise ValueError("unconfigured service forwarded")
        else:
            received = next(receive(links, 10), None)
            if not received:
                raise ValueError("missing translated datagram")
            port, frame = received
            if i < 2:
                assigned = int.from_bytes(frame[34:36], "big")
                report["ports"][i] = assigned
                flow = flow._replace(sport=assigned)
            actual = digest(port, frame)
            if actual != digest(1 - flow.ingress, flow.frame(True)):
                report["unexpected"] += 1
                raise ValueError("unexpected translated datagram")
            report["observed"].append(actual)
        report["steps"].append(flow.name)
    if any(receive(links, 2)):
        report["unexpected"] += 1
        raise ValueError("late or duplicate datagram")


def replay(raw, capture):
    if len(raw) > 4096 or len(capture) > 4096:
        raise ValueError("oversized result")
    report = json.loads(raw)
    if raw != encode(report):
        raise ValueError("unexpected report representation")
    verify(report, hashlib.sha256(capture).hexdigest())
    return report


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        with Path(sys.argv[2]).open("rb") as traffic, Path(sys.argv[3]).open("rb") as capture:
            replay(traffic.read(4097), capture.read(4097))
        print("Two PAT clients, TCP and UDP service replies and the unmapped port check passed.")
        return
    if len(sys.argv) != 1 or REPORT.exists():
        raise ValueError("use a fresh isolated lab")
    report = {
        "schema": SCHEMA,
        "readback_sha256": hashlib.sha256(READBACK.read_bytes()).hexdigest(),
        "steps": [],
        "ports": [0, 0],
        "observed": [],
        "unexpected": 0,
    }
    with ExitStack() as stack:
        links = []
        for port in (INSIDE, OUTSIDE):
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.bind((LOCAL, 21701 + port))
            sock.connect((LOCAL, 21711 + port))
            links.append(sock)
        try:
            exercise(links, report)
            verify(report)
        finally:
            with REPORT.open("xb") as output:
                output.write(encode(report))


def encode(report):
    return (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("ascii")


if __name__ == "__main__":
    main()
