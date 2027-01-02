"""Isolated VRF-to-global PAT on two Ethernet VLANs using the same client tuple."""

from __future__ import annotations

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
    from . import edge_peer as edge
    from .rip_peer import ARP
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import edge_peer as edge
    from rip_peer import ARP

REPORT = Path("/captures/vrf-pat.json")
SCHEMA = "opennv-c8000v-vrf-pat-v1"
VLAN = (10, 20)
LAN, WAN = 0, 1
CLIENT = edge.CLIENTS[0]
MAC = {
    10: bytes.fromhex("020000000021"),
    20: bytes.fromhex("020000000022"),
    30: bytes.fromhex("020000000023"),
    40: bytes.fromhex("020000000024"),
    0: edge.HOST_MAC[edge.REMOTE],
}
# Send both requests before either reply, then answer the second client first.
ORDER = ((10, False), (20, False), (20, True), (10, True))
MARKER = edge.MARKER + b"vrf-"


def tag(vlan):
    return struct.pack("!HH", 0x8100, vlan) if vlan else b""


def frame(vlan, reply, public_port, *, routed, phase=""):
    """Identical addresses and ports on the two inside LANs. MAC, tag and test marker differ."""
    if vlan not in VLAN:
        raise ValueError("unexpected customer VLAN")
    suffix = f"-{phase}" if phase else ""
    if reply:
        flow = edge.Flow(f"vrf-{vlan}-reply{suffix}", edge.REMOTE, CLIENT, 9500, public_port)
    else:
        flow = edge.Flow(f"vrf-{vlan}-request{suffix}", CLIENT, edge.REMOTE, public_port, 9500)
    data = flow.frame(routed)
    if reply != routed:
        return data
    router = edge.ROUTER_MAC[LAN]
    header = MAC[vlan] + router if reply else router + MAC[vlan]
    return header + tag(vlan) + data[12:]


def digest(link, data):
    """Reuse the IP and transport checks and bind the original VLAN to the digest."""
    if link == LAN and data[12:16] in (tag(10), tag(20)):
        vlan = data[12:16]
        plain = data[:12] + data[16:]
    elif link == WAN and data[12:14] == b"\x08\x00":
        vlan, plain = b"", data
    else:
        raise ValueError("unexpected VLAN or link")
    if not plain[42:].startswith(MARKER) or plain[23] != 17:
        raise ValueError("wrong PAT payload")
    return hashlib.sha256(vlan + bytes.fromhex(edge.digest(link, plain))).hexdigest()


def expected(ports, capture):
    if (
        type(ports) is not list
        or len(ports) != 2
        or not all(type(value) is int and 1 <= value <= 65535 for value in ports)
        or ports[0] == ports[1]
    ):
        raise ValueError("translated ports must be distinct")
    return {
        "schema": SCHEMA,
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "arp_confirmed": [0, 10, 20],
        "ports": ports,
        "unmapped_port": unused(ports),
        "silent_seconds": 3,
        "observed": [
            [
                vlan,
                "reply" if reply else "request",
                digest(
                    LAN if reply else WAN, frame(vlan, reply, ports[VLAN.index(vlan)], routed=True)
                ),
            ]
            for vlan, reply in ORDER
        ],
        "complete": True,
    }


def unused(ports):
    return next(port for port in (65529, 65530, 65531) if port not in ports)


def replay(raw, capture):
    if len(raw) > 4096 or len(capture) > 4096 or not capture:
        raise ValueError("invalid VRF NAT evidence length")
    report = json.loads(raw)
    if not isinstance(report, dict) or raw != edge.encode(expected(report.get("ports"), capture)):
        raise ValueError("incomplete or inconsistent VRF NAT evidence")
    return report


def arp(vlan, answer=False, *, client=CLIENT, mac=None):
    if mac is None:
        mac = MAC[vlan]
    router = edge.ROUTER_MAC[LAN if vlan else WAN]
    dest = router if answer else b"\xff" * 6
    host = socket.inet_aton(client if vlan else edge.REMOTE)
    gateway = socket.inet_aton("192.0.2.1" if vlan else edge.PUBLIC)
    return (
        dest
        + mac
        + tag(vlan)
        + ARP
        + (b"\0\2" if answer else b"\0\1")
        + mac
        + host
        + (router if answer else bytes(6))
        + gateway
    ).ljust(60, b"\0")


def send(sock, data):
    if sock.send(data) != len(data):
        raise OSError("partial Ethernet write")


def receive(links, seconds, confirmed, *, vlans=VLAN, tcp=False, all_udp=False, hosts=None):
    """Handle router ARP on the private links, including during the silent control."""
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        for sock in select.select(links, [], [], left)[0]:
            data = sock.recv(65536)
            side = links.index(sock)
            for vlan in vlans if side == LAN else (0,):
                offset = 12 + len(tag(vlan))
                if data[12 : offset + 8] != tag(vlan) + ARP:
                    continue
                body = data[offset + 8 : offset + 30]
                if len(body) != 22:
                    continue
                # With multiple hosts on one tag the target IP selects the peer MAC.
                target = socket.inet_ntoa(body[18:22])
                key = vlan if hosts is None else (vlan, target)
                mac = MAC[vlan] if hosts is None else hosts.get(key)
                if mac is None:
                    continue
                reply = arp(vlan, True, client=CLIENT if hosts is None else target, mac=mac)
                peer = reply[offset + 8 : offset + 30]
                if (
                    data[6:12] != body[2:8]
                    or body[2:8] != peer[12:18]
                    or body[8:12] != peer[18:22]
                    or body[18:22] != peer[8:12]
                ):
                    continue
                if body[:2] == b"\0\1" and data[:6] in (mac, b"\xff" * 6):
                    send(sock, reply)
                elif body[:2] == b"\0\2" and data[:6] == body[12:18] == mac:
                    confirmed.add(key)
            # Do not filter a leaked or malformed tagged response by its expected VLAN.
            # An ICMP unreachable may quote the UDP request and is not UDP delivery.
            offset = 18 if data[12:14] == b"\x81\x00" else 14
            if tcp:
                # Pure ACKs and connection setup carry no payload marker.
                if (
                    data[offset - 2 : offset] == b"\x08\x00"
                    and data[offset + 9 : offset + 10] == b"\x06"
                ):
                    yield side, data
            elif (
                all_udp
                and data[offset - 2 : offset] == b"\x08\x00"
                and data[offset + 9 : offset + 10] == b"\x11"
            ):
                # Even an altered payload must fail an idle-session silence check.
                yield side, data
            elif MARKER in data and data[offset + 9 : offset + 10] != b"\x01":
                yield side, data


def exercise(links, report):
    confirmed = set()
    for _ in range(90):
        for vlan in {0, *VLAN} - confirmed:
            send(links[LAN if vlan else WAN], arp(vlan))
        if next(receive(links, 1, confirmed), None):
            raise ValueError("unexpected packet during ARP")
        report["arp_confirmed"] = sorted(confirmed)
        if len(confirmed) == 3:
            break
    else:
        raise ValueError("missing tagged LAN or WAN ARP response")
    ports = report["ports"]
    for vlan, reply in ORDER:
        slot = VLAN.index(vlan)
        print(f"C8000V stage: VRF PAT VLAN {vlan} {'reply' if reply else 'request'}", flush=True)
        if (vlan, reply) == (20, True):
            report["unmapped_port"] = unused(ports)
            send(links[WAN], frame(10, True, report["unmapped_port"], routed=False))
            if next(receive(links, 3, confirmed), None):
                raise ValueError("unexpected forwarding on an unassigned public port")
            report["silent_seconds"] = 3
        send(links[WAN if reply else LAN], frame(vlan, reply, ports[slot], routed=False))
        got = next(receive(links, 15, confirmed), None)
        if got is None:
            raise ValueError("no translated packet")
        side, packet = got
        actual = digest(side, packet)
        if not reply:
            ports[slot] = int.from_bytes(packet[34:36], "big")
            if ports[0] == ports[1]:
                raise ValueError("overlapping clients received one public port")
        target = frame(vlan, reply, ports[slot], routed=True)
        if actual != digest(LAN if reply else WAN, target):
            raise ValueError("wrong address, MAC, tag, payload or port")
        report["observed"].append([vlan, "reply" if reply else "request", actual])
    if next(receive(links, 3, confirmed), None):
        raise ValueError("late or duplicate VRF translation")
    report["complete"] = True


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        replay(Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).read_bytes())
        return
    if len(sys.argv) != 1 or REPORT.exists():
        raise ValueError("use a fresh isolated lab")
    capture = edge.READBACK.read_bytes()
    report = {
        "schema": SCHEMA,
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "ports": [0, 0],
        "observed": [],
        "complete": False,
    }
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
