"""Asynchronous single-hop static BFD experiment on a disconnected C8000V.

Only QEMU's two loopback Ethernet sockets are used. IPs, responses, deadlines
and the plan are fixed. The only artifact contains bounded per-window counts.
"""

from __future__ import annotations

import json
import os
import random
import select
import socket
import struct
import time
from contextlib import ExitStack
from pathlib import Path

from .bfd_wire import BFDPeer, BFDState, ControlPacket
from .rip_peer import (
    ARP,
    GATEWAY,
    HOST,
    IP,
    IPV4,
    LAN,
    MAC,
    PARTNER,
    Endpoints,
    arp_frame,
    arp_from_router,
    checksum,
    datagram,
)

OUTPUT = Path("/captures/bfd-path.json")
BMAC = bytes.fromhex("020000009003")
BACKUP = IP("192.0.2.3")
DISC = 0x524F4246
DEST = {
    "connected": HOST[PARTNER],
    "alternate": BACKUP,
    "single": IP("198.18.5.9"),
    "floating": IP("198.51.100.9"),
}
# Keep the transition windows separate from assertions of steady state.
# Values are (one-second rounds, synthetic peer transmitting, steady state).
PLAN = {
    "baseline": (12, False, "down"),
    "negotiate": (20, True, None),
    "active": (16, True, "up"),
    "interrupt": (24, False, None),
    "withdrawn": (16, False, "down"),
    "restart": (20, True, None),
    "recovered": (16, True, "up"),
}
TALLIES = (
    "sent",
    "tx",
    "down",
    "init",
    "up",
    "poll",
    "final",
    "expired",
    "connected",
    "alternate",
    "single",
    "primary",
    "backup",
    "connected_return",
    "alternate_return",
    "single_return",
    "primary_return",
    "backup_return",
)


def control_frame(payload, router):
    udp = struct.pack("!HHHH", 53001, 3784, 8 + len(payload), 0) + payload
    pseudo = HOST[0] + GATEWAY[0] + struct.pack("!HH", 17, len(udp))
    udp = udp[:6] + struct.pack("!H", checksum(pseudo + udp) or 65535) + udp[8:]
    return router + MAC[0] + IPV4 + datagram(HOST[0], GATEWAY[0], 17, udp, 255, 0)


def control_payload(frame, router):
    ip = frame[14:]
    if frame[12:14] != IPV4 or len(ip) < 28 or ip[9] != 17:
        return None
    offset = 4 * (ip[0] & 15)
    if ip[offset + 2 : offset + 4] != struct.pack("!H", 3784):
        return None
    udp = ip[20:52]
    pseudo = ip[12:20] + struct.pack("!HH", 17, 32)
    if (
        frame[:12] != MAC[0] + router
        or ip[0] != 69
        or len(ip) < 52
        or int.from_bytes(ip[2:4], "big") != 52
        or checksum(ip[:20])
        or ip[8] != 255
        or int.from_bytes(ip[6:8], "big") & 0x3FFF
        or ip[12:20] != GATEWAY[0] + HOST[0]
        or int.from_bytes(udp[:2], "big") < 49152
        or udp[4:6] != b"\x00\x20"
        or (udp[6:8] != bytes(2) and checksum(pseudo + udp))
    ):
        raise ValueError("control-envelope")
    return udp[8:]


def backup_arp(router=None):
    return (
        (router or b"\xff" * 6)
        + BMAC
        + ARP
        + struct.pack("!H", 2 if router else 1)
        + BMAC
        + BACKUP
        + (router or bytes(6))
        + GATEWAY[0]
    ).ljust(60, b"\x00")


def backup_event(frame):
    if (
        len(frame) < 42
        or frame[12:20] != ARP
        or frame[6:12] != frame[22:28]
        or frame[28:32] != GATEWAY[0]
        or frame[38:42] != BACKUP
        or frame[6] & 1
        or frame[6:12] in (*MAC, BMAC, bytes(6))
    ):
        return None
    if frame[20:22] == b"\x00\x01" and frame[:6] in (BMAC, b"\xff" * 6):
        return "query"
    if frame[20:22] == b"\x00\x02" and frame[:6] == frame[32:38] == BMAC:
        return "answer"
    return None


def echo(target, serial, *, reply=False, ttl=64):
    src, dst = (target, HOST[LAN]) if reply else (HOST[LAN], target)
    icmp = (
        struct.pack("!BBHHH", 0 if reply else 8, 0, 0, 0x4246, serial)
        + b"OpenNV-static-BFD-paired-flow"
    )
    icmp = icmp[:2] + struct.pack("!H", checksum(icmp)) + icmp[4:]
    return datagram(src, dst, 1, icmp, ttl, serial)


def verify(report):
    """Validate the full time series independently from the relay process."""
    if type(report) is not dict or list(report) != list(PLAN):
        raise ValueError("incomplete-path-series")
    for name, (rounds, transmitting, stable) in PLAN.items():
        row = report[name]
        if (
            type(row) is not dict
            or set(row) != set(TALLIES)
            or any(type(v) is not int or not 0 <= v <= 4096 for v in row.values())
            or row["sent"] != rounds
            or row["primary"] + row["backup"] > rounds
            or row["poll"] > row["down"] + row["init"] + row["up"]
            or row["expired"] > row["down"]
            or (
                transmitting
                and (row["tx"] < 3 or row["final"] != row["poll"] or row["tx"] < row["final"])
            )
            or (not transmitting and (row["tx"] or row["final"]))
        ):
            raise ValueError("inconsistent-path-counts")
        for key in ("connected", "alternate", "single", "primary", "backup"):
            if not row[key + "_return"] <= row[key] <= rounds:
                raise ValueError("inconsistent-return-counts")
        # Both Ethernet paths, including the silent host, must stay usable.
        for key in ("connected", "alternate"):
            if 4 * row[key + "_return"] < 3 * rounds:
                raise ValueError("lost-connected-control")
        if stable is None:
            continue
        if stable == "up":
            if (
                row["down"]
                or row["init"]
                or row["up"] < 4
                or row["backup"]
                or 4 * min(row["primary_return"], row["single_return"]) < 3 * rounds
            ):
                raise ValueError("missing-primary-path")
        elif row["up"] or row["single"] or row["primary"] or 4 * row["backup_return"] < 3 * rounds:
            raise ValueError("missing-backup-or-withdrawal")
    if not report["interrupt"]["down"] + report["withdrawn"]["down"]:
        raise ValueError("missing-router-down")


def load_report(path):
    raw = path.read_bytes()
    if len(raw) > 16384:
        raise ValueError("large-summary")
    report = json.loads(raw)
    if raw != (json.dumps(report, indent=2) + "\n").encode("ascii"):
        raise ValueError("noncanonical-summary")
    return report


class Relay(Endpoints):
    def __init__(self, stack):
        self.open_links(stack)
        self.alternate = None
        self.pending_replies = {}
        self.session = None
        self.next_tx = self.expires = float("inf")
        self.interval = 1.0
        self.rng = random.Random(8240)

    def open_links(self, stack):
        super().__init__(stack)

    def gateway_pair_allowed(self):
        return self.routers[0] != self.routers[1]

    def save_progress(self, report):
        OUTPUT.write_text(json.dumps(report, indent=2) + "\n")

    def stage(self, name):
        print("C8000V stage: static BFD " + name, flush=True)

    def send_control(self, payload, row):
        self.senders[PARTNER].send(control_frame(payload, self.routers[PARTNER]))
        row["tx"] += 1
        self.next_tx = time.monotonic() + self.interval * self.rng.uniform(0.76, 0.90)

    def control(self, payload, row):
        try:
            packet = ControlPacket.decode(payload)
        except ValueError as error:
            raise ValueError("control-payload") from error
        if packet.state == BFDState.ADMIN_DOWN or packet.your_discriminator not in (0, DISC):
            raise ValueError("unexpected-control-state")
        row[packet.state.name.lower()] += 1
        row["poll"] += int(packet.poll)
        row["expired"] += int(packet.state == BFDState.DOWN and packet.diagnostic == 1)
        if self.session is None:
            return
        try:
            response = self.session.receive(payload)
        except ValueError as error:
            raise ValueError("session-mismatch") from error
        self.interval = max(1.0, packet.required_min_rx_us / 1e6)
        self.expires = time.monotonic() + packet.detect_mult * max(
            0.5, packet.desired_min_tx_us / 1e6
        )
        if response is not None:
            row["final"] += int(ControlPacket.decode(response).final)
            self.send_control(response, row)

    def ingest(self, port, frame, row):
        kind = arp_from_router(port, frame)
        alternate = backup_event(frame) if port == PARTNER else None
        if kind or alternate:
            if self.routers[port] not in (None, frame[6:12]) or (
                port == PARTNER and self.alternate not in (None, frame[6:12])
            ):
                raise ValueError("gateway-changed")
            if kind == "query":
                self.senders[port].send(arp_frame(port, frame[6:12]))
            elif alternate == "query":
                self.senders[port].send(backup_arp(frame[6:12]))
            elif kind == "answer":
                self.routers[port] = frame[6:12]
            else:
                self.alternate = frame[6:12]
            return
        if row is None or frame[12:14] != IPV4:
            return
        router = self.routers[port]
        payload = control_payload(frame, router)
        if payload is not None:
            if port != PARTNER:
                raise ValueError("control-port")
            self.control(payload, row)
        if frame[23:24] != b"\x01" or frame[34:35] not in (b"\x08", b"\x00"):
            return
        if frame[6:12] != router:
            raise ValueError("echo-sender")
        if port == LAN:
            match = self.pending_replies.pop(frame[14:], None)
            if match is None or frame[:6] != MAC[LAN]:
                raise ValueError("unexpected-return")
            stats, key = match
            stats[key + "_return"] += 1
            return
        match = self.pending.pop(frame[14:], None)
        if match is None or frame[:6] not in (MAC[PARTNER], BMAC):
            raise ValueError("unexpected-egress")
        stats, key, serial = match
        dst = DEST[key]
        if key == "floating":
            key = "primary" if frame[:6] == MAC[PARTNER] else "backup"
        elif (key == "alternate") != (frame[:6] == BMAC):
            raise ValueError("unexpected-next-hop")
        stats[key] += 1
        self.pending_replies[echo(dst, serial, reply=True, ttl=63)] = (stats, key)
        self.senders[PARTNER].send(router + frame[:6] + IPV4 + echo(dst, serial, reply=True))

    def listen(self, seconds, row=None):
        end = time.monotonic() + seconds
        while (now := time.monotonic()) < end:
            if now >= self.expires and self.session is not None:
                if self.session.state == BFDState.UP:
                    raise ValueError("local-expiry")
                self.session = BFDPeer(DISC)
                self.expires = float("inf")
            if now >= self.next_tx and self.session is not None:
                self.send_control(self.session.send(), row)
            wait = max(0, min(end, self.next_tx, self.expires) - time.monotonic())
            ready, _, _ = select.select(self.senders, [], [], wait)
            for link in ready:
                self.ingest(self.links[link], link.recv(65536), row)

    def run(self):
        for _ in range(45):
            for port in (PARTNER, LAN):
                self.senders[port].send(arp_frame(port))
            self.senders[PARTNER].send(backup_arp())
            self.listen(2)
            if all(self.routers) and self.alternate:
                break
        if (
            not all(self.routers)
            or not self.gateway_pair_allowed()
            or self.alternate != self.routers[0]
        ):
            raise ValueError("arp-timeout")
        report = {}
        serial = 0
        for name, (rounds, active, _) in PLAN.items():
            self.stage(name)
            if active and self.session is None:
                self.session = BFDPeer(DISC)
                self.next_tx = 0.0
                self.interval = 1.0
            elif not active:
                self.session = None
                self.next_tx = self.expires = float("inf")
            report[name] = row = dict.fromkeys(TALLIES, 0)
            for _ in range(rounds):
                serial += 1
                for key, dst in DEST.items():
                    self.pending[echo(dst, serial, ttl=63)] = row, key, serial
                    self.senders[LAN].send(self.routers[LAN] + MAC[LAN] + IPV4 + echo(dst, serial))
                row["sent"] += 1
                self.listen(1, row)
                self.save_progress(report)
        verify(report)


if __name__ == "__main__":
    if (
        os.environ.get("ROSETTA_C8000V_READBACK") != "bfd-static"
        or not Path("/.dockerenv").is_file()
        or OUTPUT.exists()
        or {
            name
            for _, name in socket.if_nameindex()
            if int((Path("/sys/class/net") / name / "flags").read_text(), 16) & 1
        }
        != {"lo"}
    ):
        raise SystemExit("Requires a fresh private C8000V runner")
    with ExitStack() as stack:
        try:
            Relay(stack).run()
        except ValueError as exc:
            print("C8000V stage: static BFD stopped " + str(exc), flush=True)
            raise SystemExit(1) from None
