"""Small raw Ethernet probe worker for the isolated competing-route cEOS lab."""

import json
import select
import socket
import struct
import sys
import time

PORTS = ("labdata0", "labaccess2", "labaccess3")
IPS = ("192.0.2.102", "192.0.2.106", "198.51.100.2")
GATEWAY = "198.51.100.1"
SRC = IPS[2]
ALLOWED = "203.0.113.10"
DENIED = "203.0.113.130"
MARK = b"opennv-competing-traffic-v1"
PHASES = {"backup": 1, "both": 2, "withdrawn": 3, "restored": 4, "empty": 5}
EXPECTED = {
    "backup": "backup",
    "both": "primary",
    "withdrawn": "backup",
    "restored": "primary",
    "empty": "none",
}


def checksum(data):
    if len(data) & 1:
        data += b"\0"
    total = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    while total >> 16:
        total = (total & 65535) + (total >> 16)
    return (~total) & 65535


def packet(dst, index, ttl=64, phase="both"):
    srcb, dstb = socket.inet_aton(SRC), socket.inet_aton(dst)
    payload = MARK + struct.pack("!BBH", PHASES[phase], 1 if dst == ALLOWED else 2, index)
    length = 8 + len(payload)
    udp = struct.pack("!HHHH", 41000 + index, 42000, length, 0) + payload
    udp = (
        udp[:6]
        + struct.pack("!H", checksum(srcb + dstb + struct.pack("!HH", 17, length) + udp) or 65535)
        + payload
    )
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + length, index, 0x4000, ttl, 17, 0, srcb, dstb)
    ip = ip[:10] + struct.pack("!H", checksum(ip)) + ip[12:]
    return ip + udp


def valid_ipv4_udp(frame, dst, index, phase):
    if len(frame) < 14 + 20 + 8 or frame[12:14] != b"\x08\x00":
        return False
    ip = frame[14:]
    ihl = (ip[0] & 15) * 4
    if ihl != 20 or ip[9] != 17 or ip[8] != 63 or socket.inet_ntoa(ip[16:20]) != dst:
        return False
    total = struct.unpack("!H", ip[2:4])[0]
    if total != len(ip) or checksum(ip[:ihl]) != 0:
        return False
    udp = ip[ihl:]
    ulen = struct.unpack("!H", udp[4:6])[0]
    if ulen != len(udp) or struct.unpack("!HH", udp[:4]) != (41000 + index, 42000):
        return False
    if checksum(ip[12:20] + struct.pack("!HH", 17, ulen) + udp) != 0:
        return False
    return udp[8:] == MARK + struct.pack("!BBH", PHASES[phase], 1 if dst == ALLOWED else 2, index)


def run(phase, expected):
    if phase not in PHASES or expected != EXPECTED[phase]:
        raise ValueError("invalid phase or expected provider")
    links = {}
    try:
        for name in PORTS:
            s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0)
            s.setsockopt(263, 23, 1)  # PACKET_IGNORE_OUTGOING
            s.bind((name, 3))  # ETH_P_ALL
            s.setblocking(False)
            links[name] = s
        mac = {n: s.getsockname()[4] for n, s in links.items()}
        if any(len(v) != 6 for v in mac.values()) or len(set(mac.values())) != 3:
            raise ValueError("missing or duplicate endpoint MAC")
        client = links["labaccess3"]
        # Learn the cEOS client-link MAC using a standard ARP request.
        client.send(
            b"\xff" * 6
            + mac["labaccess3"]
            + b"\x08\x06"
            + struct.pack("!HHBBH", 1, 0x0800, 6, 4, 1)
            + mac["labaccess3"]
            + socket.inet_aton(SRC)
            + bytes(6)
            + socket.inet_aton(GATEWAY)
            + bytes(18)
        )
        gateway_mac = None
        until = time.monotonic() + 1.0
        while time.monotonic() < until and gateway_mac is None:
            ready, _, _ = select.select([client], [], [], max(0, until - time.monotonic()))
            if ready:
                f = client.recv(2048)
                if (
                    len(f) >= 42
                    and f[12:14] == b"\x08\x06"
                    and f[20:22] == b"\0\2"
                    and f[28:32] == socket.inet_aton(GATEWAY)
                ):
                    gateway_mac = f[22:28]
        if gateway_mac is None:
            raise ValueError("cEOS gateway did not answer ARP")

        counters = {"primary": 0, "backup": 0, "denied": 0}
        wanted = expected
        probes = [(ALLOWED, i) for i in range(1, 4)] + [(DENIED, i) for i in range(11, 14)]
        frames = [
            gateway_mac + mac["labaccess3"] + b"\x08\x00" + packet(dst, i, phase=phase)
            for dst, i in probes
        ]
        for frame in frames:
            if client.send(frame) != len(frame):
                raise ValueError("partial packet send")
        end = time.monotonic() + 1.5
        seen = set()
        while time.monotonic() < end:
            ready, _, _ = select.select(
                list(links.values()), [], [], max(0, end - time.monotonic())
            )
            if not ready:
                break
            for sock in ready:
                port = (
                    "primary"
                    if sock is links["labdata0"]
                    else "backup"
                    if sock is links["labaccess2"]
                    else "client"
                )
                frame = sock.recv(2048)
                # ICMP errors can quote the complete original datagram; they are not forwarding evidence.
                if len(frame) >= 34 and frame[12:14] == b"\x08\x00" and frame[23] == 1:
                    continue
                if (
                    MARK in frame
                    and frame[12:14] == b"\x08\x00"
                    and len(frame) >= 34
                    and frame[23] == 17
                ):
                    match = next(
                        ((dst, i) for dst, i in probes if valid_ipv4_udp(frame, dst, i, phase)),
                        None,
                    )
                    if match is None:
                        raise ValueError("malformed marked UDP delivery")
                    dst, i = match
                    key = (dst, i, port)
                    if (
                        port in ("primary", "backup")
                        and frame[:6] != mac["labdata0" if port == "primary" else "labaccess2"]
                    ):
                        raise ValueError("delivery used the wrong peer-link MAC")
                    if key in seen:
                        raise ValueError("duplicate delivery")
                    seen.add(key)
                    if dst == DENIED:
                        counters["denied"] += 1
                    elif port in ("primary", "backup"):
                        counters[port] += 1
                    else:
                        raise ValueError("permitted packet returned on client link")
        permitted = sum(1 for dst, _ in probes if dst == ALLOWED)
        actual = {
            "primary": sum(1 for dst, i, p in seen if dst == ALLOWED and p == "primary"),
            "backup": sum(1 for dst, i, p in seen if dst == ALLOWED and p == "backup"),
        }
        if counters["denied"] or actual != {
            "primary": permitted if wanted == "primary" else 0,
            "backup": permitted if wanted == "backup" else 0,
        }:
            raise ValueError("observed route delivery did not match expected provider")
        print(json.dumps(counters, separators=(",", ":")))
    finally:
        for sock in links.values():
            sock.close()


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2])
