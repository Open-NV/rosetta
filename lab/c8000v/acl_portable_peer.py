"""Only fixed test addresses, synthetic traffic and private QEMU Ethernet sockets."""

import select
import socket
import struct
import sys
import time
from contextlib import ExitStack
from ipaddress import ip_address
from pathlib import Path

if __package__:
    from .acl6_peer import LAN, LOCAL, MAC, PARTNER, ROUTER_MAC, checksum, ethernet
else:
    # The lab invokes this file directly with python3 -I.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from acl6_peer import LAN, LOCAL, MAC, PARTNER, ROUTER_MAC, checksum, ethernet

PHASES = ("unbound", "attached", "detached", "reapplied")
FAMILIES = ("ipv4", "ipv6")
CASES = (
    "udp-5299",
    "udp-5300",
    "udp-5305",
    "udp-5310",
    "udp-5311",
    "tcp-443",
    "tcp-444",
    "wrong-source",
    "wrong-destination",
    "reverse",
)
PORTS = (5299, 5300, 5305, 5310, 5311, 443, 444, 5305, 443, 5299)
V4 = tuple(ip_address(x).packed for x in ("192.0.2.53", "198.51.100.10"))
V6 = tuple(ip_address(x).packed for x in ("2001:db8:2::10", "2001:db8:1::53"))


def ingress(family, case):
    # IPv4 enters port 1. IPv6 leaves port 1. Reverse probes are unfiltered.
    return FAMILIES.index(family) ^ int(case == "reverse")


def pseudo(src, dst, proto, length, version):
    fields = (
        struct.pack("!I3xB", length, proto)
        if version == 6
        else struct.pack("!BBH", 0, proto, length)
    )
    return src + dst + fields


def probe(phase, family, case, attempt, routed=False):
    i = ingress(family, case)
    version = 4 if family == "ipv4" else 6
    addresses = V4 if version == 4 else V6
    src, dst = addresses[i], addresses[1 - i]
    if case == "wrong-source":
        src = ip_address("192.0.2.54" if version == 4 else "2001:db8:1::54").packed
    if case == "wrong-destination":
        dst = ip_address("198.51.100.11" if version == 4 else "2001:db8:2::11").packed
    marker = f"OpenNV-acl-portable-{phase}-{family}-{case}-{attempt}".encode("ascii")
    idx = CASES.index(case)
    sport, dport = 41000 + attempt + idx * 4, PORTS[idx]
    if case.startswith("tcp") or case == "wrong-destination":
        proto, offset = 6, 16
        segment = struct.pack(
            "!HHIIHHHH", sport, dport, 0x10203040 + attempt, 0, 0x5002, 4096, 0, 0
        )
    else:
        proto, offset = 17, 6
        segment = struct.pack("!HHHH", sport, dport, 8 + len(marker), 0)
    segment += marker
    value = checksum(pseudo(src, dst, proto, len(segment), version) + segment) or 0xFFFF
    segment = segment[:offset] + struct.pack("!H", value) + segment[offset + 2 :]
    ttl = 63 if routed else 64
    if version == 4:
        kind = b"\x08\x00"
        header = struct.pack(
            "!BBHHHBBH4s4s", 0x45, 0, 20 + len(segment), sport, 0, ttl, proto, 0, src, dst
        )
        header = header[:10] + struct.pack("!H", checksum(header)) + header[12:]
    else:
        kind = b"\x86\xdd"
        header = struct.pack("!IHBB16s16s", 6 << 28, len(segment), proto, ttl, src, dst)
    if routed:
        return ethernet(MAC[1 - i], ROUTER_MAC[1 - i], header + segment, kind)
    return ethernet(ROUTER_MAC[i], MAC[i], header + segment, kind)


def forwarded(port, frame, phase, family, case, attempt):
    return port == 1 - ingress(family, case) and frame == probe(
        phase, family, case, attempt, routed=True
    )


class Endpoints:
    def __init__(self, stack, links=None):
        if links is None:
            links = []
            for port in (PARTNER, LAN):
                link = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
                link.bind((LOCAL, 21701 + port))
                link.connect((LOCAL, 21711 + port))
                links.append(link)
        self.senders = links
        self.links = {link: port for port, link in enumerate(links)}
        self.sent = set()
        self.received = set()
        self.counts = [0] * (len(CASES) * len(FAMILIES))
        self.duplicates = False

    def send(self, phase, family, case, attempt):
        frame = probe(phase, family, case, attempt)
        if self.senders[ingress(family, case)].send(frame) != len(frame):
            raise OSError("partial probe")
        self.sent.add((family, case, attempt))

    def record(self, port, frame, phase):
        for family, case, attempt in self.sent:
            if forwarded(port, frame, phase, family, case, attempt):
                key = family, case, attempt
                if attempt:
                    if key in self.received:
                        self.duplicates = True
                    else:
                        self.counts[FAMILIES.index(family) * len(CASES) + CASES.index(case)] += 1
                self.received.add(key)
                return

    def listen(self, seconds, phase):
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            for link in select.select(self.senders, [], [], left)[0]:
                self.record(self.links[link], link.recv(65536), phase)

    def run(self, phase):
        warmup = {(family, case, 0) for family in FAMILIES for case in ("udp-5305", "reverse")}
        deadline = time.monotonic() + 25
        while not warmup <= self.received and time.monotonic() < deadline:
            for key in sorted(warmup - self.received):
                self.send(phase, *key)
            self.listen(0.5, phase)
        ready = warmup <= self.received
        for attempt in range(1, 4):
            for family in FAMILIES:
                for case in CASES:
                    self.send(phase, family, case, attempt)
                    self.listen(0.08, phase)
        self.listen(5, phase)
        return ready


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in PHASES:
        return 2
    phase = sys.argv[1]
    with ExitStack() as stack:
        endpoint = Endpoints(stack)
        ready = endpoint.run(phase)
    values = [int(ready), *endpoint.counts, int(endpoint.duplicates)]
    print("traffic|{}|{}".format(phase, "|".join(map(str, values))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
