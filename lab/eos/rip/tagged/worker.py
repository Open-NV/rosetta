"""Synthetic RIPv2 peer and LAN for two internal cEOS veth pairs only."""

import json
import os
import select
import socket
import struct
import sys
import time
from contextlib import ExitStack
from pathlib import Path

from lab.c8000v.rip_peer import (
    DEST,
    HOST,
    IPV4,
    LAN,
    MAC,
    PARTNER,
    arp_frame,
    arp_from_router,
    datagram,
    probe,
    rip_event,
    rip_update,
)
from lab.eos.mtu.worker import interface

# Each stage refreshes or poisons BOTH learned prefixes in one RIPv2 response.
# 17 is the interface suffix. It must never be confused with the wire VLAN.
STAGES = (
    ("baseline", None, None, False),
    ("wrong-tag", 17, 1, False),
    ("learned", 410, 1, True),
    ("wrong-tag-withdrawal", 17, 16, True),
    ("withdrawn", 410, 16, False),
    ("restored", 410, 1, True),
    ("cleanup", 410, 16, False),
)
COUNT = 5
TPID = b"\x81\x00"
PACKET = 263
AUXDATA = 8
IGNORE_OUTGOING = 23
TP_STATUS_VLAN_VALID = 1 << 4
TP_STATUS_VLAN_TPID_VALID = 1 << 6


def tag(frame, vlan):
    return frame[:12] + TPID + struct.pack("!H", vlan) + frame[12:]


def decode(frame, ancillary):
    # Linux may remove the outer tag before delivering a packet to AF_PACKET.
    for level, kind, value in ancillary:
        if (level, kind) == (PACKET, AUXDATA):
            flags, _, _, _, _, tci, tpid = struct.unpack_from("=IIIHHHH", value)
            if flags & TP_STATUS_VLAN_VALID:
                if flags & TP_STATUS_VLAN_TPID_VALID and tpid != 0x8100:
                    raise ValueError("unexpected outer tag protocol")
                frame = tag(frame, tci)
    if frame[12:14] != TPID:
        return None, frame
    return int.from_bytes(frame[14:16], "big") & 4095, frame[:12] + frame[16:]


def payloads(serial, ttl):
    # Verify destination and payload, IPv4 checksum and the exact one-hop TTL change.
    for number, (name, dst) in enumerate(DEST.items()):
        yield name, PARTNER, probe(dst, serial + number, ttl)
    seq = serial + 3
    yield (
        "reverse",
        LAN,
        datagram(DEST["permit"], HOST[LAN], 1, probe(HOST[LAN], seq)[20:], ttl, seq),
    )


def collect(stack, stage):
    if not Path("/.dockerenv").is_file() or os.getenv("ROSETTA_EOS_RIP_TAGGED") != "1":
        raise ValueError("expected isolated tagged RIP lab")
    _, vlan, metric, _ = STAGES[stage]
    links = []
    for number in (2, 3):
        name = interface(number)
        sock = stack.enter_context(socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0))
        sock.setsockopt(PACKET, AUXDATA, 1)
        sock.setsockopt(PACKET, IGNORE_OUTGOING, 1)
        sock.bind((name, 3))
        links.append(sock)
    macs = [None, None]
    pending, seen = {}, set()
    counts = dict.fromkeys(
        (
            "connected",
            "permit",
            "deny",
            "reverse",
            "exports",
            "requests",
            "unexpected_udp520",
            "wrong_vlan",
            "wrong_l2",
            "duplicates",
            "updates",
            "sent",
        ),
        0,
    )

    def send(port, frame, vid=410):
        wire = tag(frame, vid) if port == PARTNER else frame
        if links[port].send(wire) != len(wire):
            raise ValueError("incomplete lab transmission")

    def listen(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for sock in select.select(links, (), (), max(0.0, end - time.monotonic()))[0]:
                port = links.index(sock)
                frame, aux, flags, _ = sock.recvmsg(4096, 256)
                if flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC):
                    raise ValueError("truncated lab packet")
                vid, frame = decode(frame, aux)
                arp = arp_from_router(port, frame)
                event = rip_event(port, frame) if port == PARTNER else None
                data = (
                    frame[14 : 14 + int.from_bytes(frame[16:18], "big")]
                    if frame[12:14] == IPV4
                    else b""
                )
                if not (arp or event or data in pending):
                    continue
                if vid != (410 if port == PARTNER else None):
                    counts["wrong_vlan"] += 1
                    continue
                if arp:
                    if macs[port] is not None and macs[port] != frame[6:12]:
                        raise ValueError("lab gateway changed")
                    macs[port] = frame[6:12]
                    if arp == "query":
                        send(port, arp_frame(port, macs[port]))
                if event:
                    counts[event] += 1
                if data in pending:
                    name, expected = pending[data]
                    if port != expected or frame[:12] != MAC[port] + macs[port]:
                        counts["wrong_l2"] += 1
                    elif data in seen:
                        counts["duplicates"] += 1
                    else:
                        seen.add(data)
                        counts[name] += 1

    for _ in range(12):
        for port in (PARTNER, LAN):
            send(port, arp_frame(port))
        listen(0.5)
        if all(macs):
            break
    if not all(macs):
        return {"arp": list(map(bool, macs))}
    for _ in range(3):
        if metric is not None:
            send(PARTNER, rip_update(metric), vlan)
            counts["updates"] += 1
        listen(1)
    for n in range(COUNT):
        serial = (stage + 1) * 100 + n * 4
        for name, output, packet in payloads(serial, 63):
            pending[packet] = name, output
        for _, output, packet in payloads(serial, 64):
            source = 1 - output
            send(source, macs[source] + MAC[source] + IPV4 + packet)
        counts["sent"] += 1
        listen(0.25)
    listen(1.25)
    return counts


if __name__ == "__main__":
    with ExitStack() as stack:
        print(json.dumps(collect(stack, int(sys.argv[1]))))
