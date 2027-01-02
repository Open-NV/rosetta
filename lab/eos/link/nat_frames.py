"""Fixed UDP probes on isolated cEOS Ethernet peers, also usable for offline replay."""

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
    from lab.eos.static_paths.traffic import checksum
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from traffic import checksum

PHASES = ("before", "configured", "removed")
EXTENDED = PHASES + ("source-only", "after-source", "destination-only", "after-destination")
MARKER = b"OpenNV-static-nat-"
# Both original and translated destinations are reachable by ordinary routing.
# The receiving peer can therefore distinguish an unchanged packet from a drop.
FLOWS = {
    "source": (
        1,
        ("192.0.2.53", 45000, "198.51.100.10", 9500),
        ("198.51.100.53", 45000, "198.51.100.10", 9500),
    ),
    "source-control": (1, ("192.0.2.54", 45000, "198.51.100.10", 9500), None),
    "destination": (
        2,
        ("198.51.100.10", 45001, "192.0.2.55", 5300),
        ("198.51.100.10", 45001, "192.0.2.56", 53),
    ),
    "port-control": (2, ("198.51.100.10", 45001, "192.0.2.55", 5301), None),
}


def datagram(phase, name, attempt, endpoints, ttl):
    source, sport, destination, dport = endpoints
    addresses = socket.inet_aton(source) + socket.inet_aton(destination)
    body = MARKER + f"{phase}-{name}-{attempt}".encode("ascii")
    length = len(body) + 8
    udp = struct.pack("!HHHH", sport, dport, length, 0)
    pseudo = addresses + struct.pack("!BBH", 0, 17, length)
    check = checksum(pseudo + udp + body) or 65535
    ip = (
        struct.pack("!BBHHHBBH", 0x45, 0, length + 20, 100 + attempt, 0x4000, ttl, 17, 0)
        + addresses
    )
    return (
        ip[:10]
        + struct.pack("!H", checksum(ip))
        + addresses
        + udp[:6]
        + struct.pack("!H", check)
        + body
    )


def classify(phase, name, attempt, link, packet):
    ingress, original, changed = FLOWS[name]
    if link != 3 - ingress:
        raise ValueError("Unexpected NAT delivery link")
    for label, endpoints in (("unchanged", original), ("translated", changed)):
        if endpoints and packet == datagram(phase, name, attempt, endpoints, 63):
            return label, hashlib.sha256(packet).hexdigest()
    raise ValueError("Unexpected NAT packet, checksum, or probe identifier")


def mismatches(phase, rows):
    """Validate each packet record before comparing its outcome with the rules."""
    if phase not in EXTENDED or not isinstance(rows, list) or len(rows) != 3 * len(FLOWS):
        raise ValueError("Missing or invalid observations")
    differences = 0
    for index, row in enumerate(rows):
        attempt, offset = divmod(index, len(FLOWS))
        name = tuple(FLOWS)[offset]
        if not isinstance(row, list) or len(row) != 3 or row[0] != name:
            raise ValueError("Out-of-order UDP evidence")
        if row[1:] == ["unseen", None]:
            differences += 1
            continue
        ingress, original, changed = FLOWS[name]
        endpoints = {"translated": changed, "unchanged": original}.get(row[1])
        if endpoints is None:
            raise ValueError("Unrecognized UDP delivery")
        packet = datagram(phase, name, attempt, endpoints, 63)
        if tuple(row[1:]) != classify(phase, name, attempt, 3 - ingress, packet):
            raise ValueError("Unexpected UDP packet digest")
        should_translate = changed is not None and phase in ("configured", name + "-only")
        differences += (row[1] == "translated") != should_translate
    return differences


def replay(phase, rows):
    if mismatches(phase, rows):
        raise ValueError("Recorded UDP deliveries differ from the configured translations")


def guest(phase):
    import acl_frames
    import traffic

    if phase not in EXTENDED:
        raise ValueError("Unknown NAT phase")
    rows = []
    with ExitStack() as stack:
        links, macs = traffic.open_links(stack)
        gateways = {
            i: acl_frames.resolve(links[i], macs[i], pair)
            for i, pair in enumerate(acl_frames.PORTS, 1)
        }
        by_link = {link: i for i, link in links.items()}

        def receive(seconds):
            stop = time.monotonic() + seconds
            while (left := stop - time.monotonic()) > 0:
                ready, _, _ = select.select(list(by_link), [], [], left)
                for link in ready:
                    raw = link.recv(65536)
                    if MARKER not in raw:
                        continue
                    i = by_link[link]
                    if i not in gateways or raw[:14] != macs[i] + gateways[i] + b"\x08\x00":
                        raise ValueError("Wrong Ethernet header on NAT delivery")
                    return i, raw[14:]
            return None

        for attempt in range(3):
            for name, (i, original, _) in FLOWS.items():
                packet = datagram(phase, name, attempt, original, 64)
                frame = gateways[i] + macs[i] + b"\x08\x00" + packet
                if links[i].send(frame) != len(frame):
                    raise ValueError("Incomplete packet send")
                result = receive(2)
                if result is None:
                    rows.append([name, "unseen", None])
                else:
                    rows.append([name, *classify(phase, name, attempt, *result)])
        if receive(1):
            raise ValueError("Duplicate or late NAT probe")
        for link in links.values():
            _, drops = struct.unpack("II", link.getsockopt(263, 6, 8))
            if drops:
                raise ValueError("Packet loss in the receiving peer")
    return rows


if __name__ == "__main__":
    print(json.dumps(guest(sys.argv[1])))
