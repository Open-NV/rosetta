"""Send fixed IPv4 sizes across the two private cEOS veth pairs. No external endpoints."""

import json
import os
import select
import socket
import struct
import time
from contextlib import ExitStack
from pathlib import Path

from lab.c8000v.rip_peer import GATEWAY, HOST, IPV4, MAC, arp_frame, arp_from_router, checksum

SIZES = (128, 1492, 1493, 1500, 1501, 9000, 9001, 9214, 9216)
SAMPLES = 3


def datagram(size, serial, ttl):
    # IP total length includes the IPv4 and ICMP headers. Set Don't Fragment.
    payload = struct.pack("!HH", 4301, serial) + bytes([91]) * (size - 28)
    echo = b"\x08\x00" + struct.pack("!H", checksum(b"\x08\x00\x00\x00" + payload)) + payload
    header = struct.pack("!BBHHHBBH4s4s", 69, 0, size, serial, 0x4000, ttl, 1, 0, *HOST)
    return header[:10] + struct.pack("!H", checksum(header)) + header[12:] + echo


def interface(index):
    root = Path("/sys/class/net")
    a, b = root / ("eth%d" % index), root / ("labaccess%d" % index)
    if any((x / "iflink").read_text() != (y / "ifindex").read_text() for x, y in ((a, b), (b, a))):
        raise ValueError("wrong private pair")
    return b.name


def observe(stack):
    if not Path("/.dockerenv").is_file() or os.environ.get("ROSETTA_EOS_MTU") != "1":
        raise ValueError("wrong lab")
    links = []
    gateways = [None, None]
    for number in (2, 3):
        name = interface(number)
        link = stack.enter_context(socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0))
        link.setsockopt(263, 23, 1)  # PACKET_IGNORE_OUTGOING
        link.bind((name, 3))
        links.append(link)
    sent, seen, too_big = {}, set(), {}
    errors = set()

    def listen(duration):
        until = time.monotonic() + duration
        while time.monotonic() < until:
            for sock in select.select(links, (), (), max(0, until - time.monotonic()))[0]:
                port = links.index(sock)
                frame = sock.recv(16384)
                arp = arp_from_router(port, frame)
                if arp:
                    if gateways[port] not in (None, frame[6:12]):
                        raise ValueError("gateway changed")
                    gateways[port] = frame[6:12]
                    if arp == "query":
                        sock.send(arp_frame(port, gateways[port]))
                    continue
                if (
                    not gateways[port]
                    or frame[:14] != MAC[port] + gateways[port] + IPV4
                    or len(frame) < 42
                    or frame[14] != 69
                ):
                    continue
                packet = frame[14 : 14 + int.from_bytes(frame[16:18], "big")]
                if port == 1:
                    serial = int.from_bytes(packet[4:6], "big")
                    if serial in sent and packet == datagram(sent[serial], serial, 63):
                        if serial in seen:
                            errors.add("duplicate")
                        seen.add(serial)
                elif (
                    len(packet) >= 56
                    and packet[9] == 1
                    and packet[12:20] == GATEWAY[0] + HOST[0]
                    and packet[20:22] == b"\x03\x04"
                    and not checksum(packet[:20])
                    and not checksum(packet[20:])
                ):
                    serial = int.from_bytes(packet[32:34], "big")
                    if serial in sent and any(
                        packet[28:56] == datagram(sent[serial], serial, ttl)[:28]
                        for ttl in (63, 64)
                    ):
                        too_big[serial] = int.from_bytes(packet[26:28], "big")

    for _ in range(20):
        for ix, sock in enumerate(links):
            sock.send(arp_frame(ix))
        listen(0.25)
        if all(gateways):
            break
    if not all(gateways):
        return {"status": "arp-incomplete", "arp": list(map(bool, gateways))}
    for attempt in range(SAMPLES):
        for offset, size in enumerate(SIZES):
            serial = 4100 + attempt * len(SIZES) + offset
            try:
                links[0].send(gateways[0] + MAC[0] + IPV4 + datagram(size, serial, 64))
            except OSError:
                errors.add("send-failed")
            else:
                sent[serial] = size
            listen(0.09)
    listen(0.6)
    if seen & too_big.keys():
        errors.add("contradictory")
    return {
        "status": "measured",
        "errors": sorted(errors),
        "sizes": [
            {
                "bytes": size,
                "sent": len(ids),
                "forwarded": len(ids & seen),
                "mtu_feedback": sorted(too_big[key] for key in ids if key in too_big),
            }
            for size in SIZES
            for ids in [{k for k, v in sent.items() if v == size}]
        ],
    }


if __name__ == "__main__":
    with ExitStack() as resources:
        print(json.dumps(observe(resources)))
