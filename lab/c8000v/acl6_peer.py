"""Fixed IPv6 Ethernet ACL probes for the isolated C8000V lab."""

import select
import socket
import struct
import sys
import time
from contextlib import ExitStack

LOCAL = "127.0.0.1"
PARTNER, LAN = range(2)
HOST = tuple(
    socket.inet_pton(socket.AF_INET6, value) for value in ("2001:db8:1::10", "2001:db8::80")
)
GATEWAY = tuple(
    socket.inet_pton(socket.AF_INET6, value) for value in ("2001:db8:1::1", "2001:db8::1")
)
MAC = tuple(bytes.fromhex(value) for value in ("020000000010", "020000000080"))
ROUTER_MAC = tuple(bytes.fromhex(value) for value in ("525400123456", "525400123457"))
PORTS = (4999, 5000, 5050, 5100, 5101)
PHASES = ("unbound", "inbound", "outbound", "restored")


def checksum(data):
    if len(data) & 1:
        data += b"\x00"
    total = sum(word for (word,) in struct.iter_unpack("!H", data))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def pseudo(src, dst, proto, length):
    return src + dst + struct.pack("!I3xB", length, proto)


def udp_packet(phase, attempt, port):
    marker = f"OpenNV-acl6-{phase}-{attempt:02d}-{port}".encode("ascii")
    udp = struct.pack("!HHHH", 40000 + attempt, port, 8 + len(marker), 0) + marker
    udp = (
        udp[:6]
        + struct.pack(
            "!H", checksum(pseudo(HOST[PARTNER], HOST[LAN], 17, len(udp)) + udp) or 0xFFFF
        )
        + udp[8:]
    )
    ip = struct.pack("!IHBB16s16s", 6 << 28, len(udp), 17, 64, HOST[PARTNER], HOST[LAN])
    return ip + udp


def ethernet(dst, src, payload, kind=b"\x86\xdd"):
    return dst + src + kind + payload


def neighbor_solicitation(port):
    target = GATEWAY[port]
    dst = bytes.fromhex("ff0200000000000000000001ff") + target[-3:]
    dst_mac = bytes.fromhex("3333ff") + target[-3:]
    body = struct.pack("!BBHI16s", 135, 0, 0, 0, target) + b"\x01\x01" + MAC[port]
    body = (
        body[:2]
        + struct.pack("!H", checksum(pseudo(HOST[port], dst, 58, len(body)) + body))
        + body[4:]
    )
    ip = struct.pack("!IHBB16s16s", 6 << 28, len(body), 58, 255, HOST[port], dst)
    return ethernet(dst_mac, MAC[port], ip + body)


def neighbor_advertisement(port, frame):
    if len(frame) < 14 + 40 + 24 or frame[12:14] != b"\x86\xdd":
        return None
    ip = frame[14:]
    length = int.from_bytes(ip[4:6], "big")
    if ip[0] >> 4 != 6 or ip[6] != 58 or ip[7] != 255 or len(ip) < 40 + length:
        return None
    body = ip[40 : 40 + length]
    if len(body) != 32 or body[0:2] != b"\x87\x00" or body[4:8] != bytes(4):
        return None
    if checksum(pseudo(ip[8:24], ip[24:40], 58, len(body)) + body):
        return None
    target = body[8:24]
    solicited = bytes.fromhex("ff0200000000000000000001ff") + target[-3:]
    if (
        target != HOST[port]
        or not (ip[8:24] == GATEWAY[port] or ip[8] == 0xFE and ip[9] & 0xC0 == 0x80)
        or ip[24:40] not in (HOST[port], solicited)
        or frame[:6] not in (MAC[port], bytes.fromhex("3333ff") + target[-3:])
        or frame[6:12] != ROUTER_MAC[port]
        or body[24:] != b"\x01\x01" + ROUTER_MAC[port]
    ):
        return None
    return ethernet(frame[6:12], MAC[port], _na_packet(target, ip[8:24], MAC[port]))


def _na_packet(src, dst, mac):
    body = struct.pack("!BBHI16s", 136, 0, 0, 0x60000000, src) + b"\x02\x01" + mac
    body = body[:2] + struct.pack("!H", checksum(pseudo(src, dst, 58, len(body)) + body)) + body[4:]
    return struct.pack("!IHBB16s16s", 6 << 28, len(body), 58, 255, src, dst) + body


def forwarded(port, frame, phase, attempt):
    """Return the matching destination port for one exact, checksummed routed probe."""
    if port != LAN or len(frame) < 14 + 40 + 8 or frame[12:14] != b"\x86\xdd":
        return None
    if frame[:12] != MAC[LAN] + ROUTER_MAC[LAN]:
        return None
    ip = frame[14:]
    length = int.from_bytes(ip[4:6], "big")
    if ip[0] >> 4 != 6 or ip[6] != 17 or ip[7] != 63 or length < 8 or len(ip) != 40 + length:
        return None
    src, dst = ip[8:24], ip[24:40]
    if src != HOST[PARTNER] or dst != HOST[LAN]:
        return None
    udp = ip[40:]
    sport, dport, ulen, _ = struct.unpack("!HHHH", udp[:8])
    if ulen != len(udp) or udp[6:8] == bytes(2) or checksum(pseudo(src, dst, 17, len(udp)) + udp):
        return None
    if sport != 40000 + attempt or dport not in PORTS:
        return None
    marker = f"OpenNV-acl6-{phase}-{attempt:02d}-{dport}".encode("ascii")
    return dport if udp[8:] == marker else None


class Endpoints:
    def __init__(self, stack):
        self.links = {}
        self.senders = []
        for port in (PARTNER, LAN):
            link = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            link.bind((LOCAL, 21701 + port))
            link.connect((LOCAL, 21711 + port))
            self.links[link] = port
            self.senders.append(link)
        self.counts = dict.fromkeys(PORTS, 0)
        self.sent = set()
        self.received = set()
        self.duplicates = False

    def send_probe(self, phase, attempt, port):
        self.senders[PARTNER].send(
            ethernet(ROUTER_MAC[PARTNER], MAC[PARTNER], udp_packet(phase, attempt, port))
        )
        self.sent.add((phase, attempt, port))

    def record(self, port, frame, phase):
        for attempt in range(4):
            target = forwarded(port, frame, phase, attempt)
            key = phase, attempt, target
            if key not in self.sent:
                continue
            if key in self.received:
                if attempt:
                    self.duplicates = True
            elif attempt:
                self.counts[target] += 1
            self.received.add(key)
            break

    def listen(self, seconds, phase):
        end = time.monotonic() + seconds
        while (remaining := end - time.monotonic()) > 0:
            ready, _, _ = select.select(self.senders, [], [], remaining)
            for link in ready:
                port = self.links[link]
                frame = link.recv(65536)
                reply = neighbor_advertisement(port, frame)
                if reply:
                    link.send(reply)
                self.record(port, frame, phase)

    def run(self, phase):
        ready = False
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and not ready:
            self.senders[LAN].send(neighbor_solicitation(LAN))
            self.send_probe(phase, 0, 4999)
            self.listen(0.5, phase)
            ready = (phase, 0, 4999) in self.received
        for attempt in range(1, 4):
            for port in PORTS:
                self.send_probe(phase, attempt, port)
                self.listen(0.2, phase)
        self.listen(6, phase)
        return ready


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in PHASES:
        return 2
    phase = sys.argv[1]
    with ExitStack() as stack:
        endpoint = Endpoints(stack)
        ready = endpoint.run(phase)
    values = [endpoint.counts[p] for p in PORTS]
    print(
        "traffic|{}|{}|{}|{}|{}|{}|{}|{}".format(
            phase, int(ready), *values, int(endpoint.duplicates)
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
