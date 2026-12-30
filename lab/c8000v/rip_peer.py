"""Two Ethernet endpoints for the pinned C8000V RIP lab, using QEMU socket netdevs only."""

import json
import os
import select
import socket
import struct
import sys
import time
from contextlib import ExitStack
from pathlib import Path

IP = socket.inet_aton
LOCAL = "127.0.0.1"
PARTNER, LAN = range(2)
HOST = (IP("192.0.2.1"), IP("203.0.113.2"))
GATEWAY = (IP("192.0.2.2"), IP("203.0.113.1"))
MAC = tuple(bytes.fromhex("0200000090" + suffix) for suffix in ("01", "02"))
MULTICAST = bytes.fromhex("01005e000009")
GROUP = IP("224.0.0.9")
MASK = IP("255.255.255.0")
IMPORTS = (IP("198.18.5.0"), IP("198.51.100.0"))
ZERO = bytes(4)
DEST = {"connected": HOST[PARTNER], "permit": IP("198.51.100.9"), "deny": IP("198.18.5.9")}
# One group of uniquely numbered probes every 1.5 s. Give the poison a separate convergence window.
PLAN = {
    "baseline": (12, None),
    "learn": (50, 1),
    "poison": (16, 16),
    "withdrawn": (24, None),
    "relearn": (30, 1),
}
OBSERVATIONS = Path("/captures/rip-peer.json")
ARP = bytes.fromhex("0806000108000604")
IPV4 = bytes.fromhex("0800")


def checksum(data):
    data += bytes(len(data) % 2)
    value = sum(word for (word,) in struct.iter_unpack("!H", data))
    while value >> 16:
        value = (value & 0xFFFF) + (value >> 16)
    return value ^ 0xFFFF


def datagram(src, dst, proto, payload, ttl, serial):
    header = struct.pack(
        "!BBHHHBBH4s4s", 69, 0, 20 + len(payload), serial, 0, ttl, proto, 0, src, dst
    )
    return header[:10] + struct.pack("!H", checksum(header)) + header[12:] + payload


def rip_update(metric):
    # One datagram for both prefixes. Put the excluded route first.
    entries = b"".join(struct.pack("!HH4s4s4sI", 2, 0, net, MASK, ZERO, metric) for net in IMPORTS)
    payload = bytes.fromhex("02020000") + entries
    udp = struct.pack("!HHHH", 520, 520, len(payload) + 8, 0) + payload
    pseudo = HOST[0] + GROUP + struct.pack("!HH", 17, len(udp))
    udp = udp[:6] + struct.pack("!H", checksum(pseudo + udp) or 65535) + udp[8:]
    return MULTICAST + MAC[0] + IPV4 + datagram(HOST[0], GROUP, 17, udp, 1, 0)


def probe(dst, serial, ttl=64):
    icmp = struct.pack("!BBHHH", 8, 0, 0, 0x524F, serial) + b"OpenNV-Rosetta-RIP-probe"
    icmp = icmp[:2] + struct.pack("!H", checksum(icmp)) + icmp[4:]
    return datagram(HOST[LAN], dst, 1, icmp, ttl, serial)


def arp_frame(port, target=None):
    operation = 2 if target else 1
    return (
        (target or b"\xff" * 6)
        + MAC[port]
        + ARP
        + struct.pack("!H", operation)
        + MAC[port]
        + HOST[port]
        + (target or bytes(6))
        + GATEWAY[port]
    ).ljust(60, b"\x00")


def arp_from_router(port, frame):
    if (
        len(frame) < 42
        or frame[12:20] != ARP
        or frame[22:28] != frame[6:12]
        or frame[28:32] != GATEWAY[port]
        or frame[38:42] != HOST[port]
        or frame[6] & 1
        or frame[6:12] in (*MAC, bytes(6))
    ):
        return None
    if frame[20:22] == b"\x00\x01" and frame[:6] in (MAC[port], b"\xff" * 6):
        return "query"
    if frame[20:22] == b"\x00\x02" and frame[:6] == frame[32:38] == MAC[port]:
        return "answer"
    return None


def rip_event(port, frame):
    """Classify received UDP/520 packets. Invalid and unexpected advertisements are failures."""
    ip = frame[14:]
    if frame[12:14] != IPV4 or len(ip) < 28 or ip[9] != 17:
        return None
    offset = (ip[0] & 15) * 4
    udp = ip[offset : int.from_bytes(ip[2:4], "big")]
    if udp[2:4] != b"\x02\x08":
        return None
    if port == LAN:
        return "passive_udp520"
    pseudo = ip[12:20] + struct.pack("!HH", 17, len(udp))
    if (
        ip[0] != 69
        or checksum(ip[:20])
        or not ip[8]
        or (int.from_bytes(ip[6:8], "big") & 0x3FFF)
        or ip[12:20] != GATEWAY[0] + GROUP
        or frame[:6] != MULTICAST
        or len(udp) < 12
        or len(ip) < int.from_bytes(ip[2:4], "big")
        or udp[:6] != struct.pack("!HHH", 520, 520, len(udp))
        or (udp[6:8] != bytes(2) and checksum(pseudo + udp))
    ):
        return "unexpected_udp520"
    if udp[8:] == bytes.fromhex("01020000") + bytes(19) + b"\x10":
        return "requests"
    expected = bytes.fromhex("02020000") + struct.pack(
        "!HH4s4s4sI", 2, 0, IP("203.0.113.0"), MASK, ZERO, 1
    )
    return "exports" if udp[8:] == expected else "unexpected_udp520"


def counters():
    return dict.fromkeys(
        ("sent", *DEST, "updates", "exports", "requests", "unexpected_udp520", "passive_udp520"), 0
    )


def verify(report):
    if type(report) is not dict or list(report) != list(PLAN):
        raise ValueError("incomplete sequence")
    for phase, (rounds, metric) in PLAN.items():
        row = report[phase]
        if (
            type(row) is not dict
            or row.keys() != counters().keys()
            or any(type(v) is not int or not 0 <= v <= 4096 for v in row.values())
            or row["sent"] != rounds
            or row["updates"] != (0 if metric is None else (rounds + 2) // 3)
            or any(row[key] > rounds for key in DEST)
            or row["connected"] < rounds * 3 // 4
            or row["deny"]
            or row["unexpected_udp520"]
            or row["passive_udp520"]
        ):
            raise ValueError(f"control failure in {phase}")
        if phase in ("baseline", "withdrawn") and row["permit"]:
            raise ValueError(f"unexpected remote forwarding in {phase}")
        if phase in ("learn", "relearn") and row["permit"] < rounds // 2:
            raise ValueError(f"insufficient remote forwarding in {phase}")
    if not report["learn"]["exports"]:
        raise ValueError("missing permitted multicast response")


class Endpoints:
    def __init__(self, stack):
        self.links = {}
        self.routers = [None, None]
        self.pending = {}
        for port in (PARTNER, LAN):
            link = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            link.bind((LOCAL, 21701 + port))
            link.connect((LOCAL, 21711 + port))
            self.links[link] = port
        self.senders = list(self.links)

    def ingest(self, port, frame, row):
        kind = arp_from_router(port, frame)
        if kind:
            if self.routers[port] not in (None, frame[6:12]):
                raise ValueError("gateway identity changed")
            if kind == "query":
                self.senders[port].send(arp_frame(port, frame[6:12]))
            else:
                self.routers[port] = frame[6:12]
        if row is None:
            return
        event = rip_event(port, frame)
        if event:
            if frame[6:12] != self.routers[port]:
                raise ValueError("unrecognized RIP sender")
            row[event] += 1
        if (
            port == PARTNER
            and frame[12:14] == IPV4
            and frame[23:24] == b"\x01"
            and frame[34:35] == b"\x08"
        ):
            # Exactly the injected IP packet, with the TTL decremented and checksum recomputed.
            expected = self.pending.pop(frame[14:], None)
            if expected is None or frame[:12] != MAC[PARTNER] + self.routers[PARTNER]:
                raise ValueError("unmatched forwarded echo request")
            stats, name = expected
            stats[name] += 1

    def listen(self, seconds, row=None):
        end = time.monotonic() + seconds
        while (remaining := end - time.monotonic()) > 0:
            ready, _, _ = select.select(self.senders, [], [], remaining)
            for link in ready:
                self.ingest(self.links[link], link.recv(65536), row)

    def run(self):
        for _ in range(60):
            for port in (PARTNER, LAN):
                self.senders[port].send(arp_frame(port))
            self.listen(2)
            if all(self.routers):
                break
        if not all(self.routers) or self.routers[0] == self.routers[1]:
            raise ValueError("missing distinct gateway ARP replies")
        report = {}
        serial = 0
        for phase, (rounds, metric) in PLAN.items():
            print("C8000V stage: RIP " + phase, flush=True)
            report[phase] = row = counters()
            for number in range(rounds):
                if metric is not None and number % 3 == 0:
                    self.senders[PARTNER].send(rip_update(metric))
                    row["updates"] += 1
                serial += 1
                for name, dst in DEST.items():
                    self.pending[probe(dst, serial, 63)] = (row, name)
                    self.senders[LAN].send(self.routers[LAN] + MAC[LAN] + IPV4 + probe(dst, serial))
                row["sent"] += 1
                self.listen(1.5, row)
            OBSERVATIONS.write_text(json.dumps(report, indent=2) + "\n")
        verify(report)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--verify":
        raw = Path(sys.argv[2]).read_bytes()
        data = json.loads(raw)
        if raw != (json.dumps(data, indent=2) + "\n").encode():
            raise ValueError("noncanonical or duplicate fields")
        verify(data)
    elif (
        len(sys.argv) == 1
        and os.environ.get("ROSETTA_C8000V_READBACK") == "rip-peer"
        and Path("/.dockerenv").is_file()
        and not OBSERVATIONS.exists()
        and {
            name
            for _, name in socket.if_nameindex()
            if int((Path("/sys/class/net") / name / "flags").read_text(), 16) & 1
        }
        == {"lo"}
    ):
        with ExitStack() as resources:
            Endpoints(resources).run()
    else:
        raise SystemExit("Use run.sh rip-peer in a fresh offline runner")
