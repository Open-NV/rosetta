"""Bounded synthetic DHCPv4 lease responder for the isolated cEOS client link."""

import json
import os
import select
import socket
import struct
import sys
import time
from pathlib import Path

CLIENT_IF = "labaccess2"
SERVER_IP = bytes((192, 0, 2, 1))
BROADCAST_IP = b"\xff" * 4
BROADCAST_MAC = b"\xff" * 6
MAGIC = b"\x63\x82\x53\x63"
PACKET_LIMIT = 64
LISTEN_SECONDS = 50.0
AF_PACKET = getattr(socket, "AF_PACKET", 17)


def interface_pair(number, peer):
    root = Path("/sys/class/net")
    a, b = root / ("eth%d" % number), root / peer
    return (a / "iflink").read_text().strip() == (b / "ifindex").read_text().strip() and (
        b / "iflink"
    ).read_text().strip() == (a / "ifindex").read_text().strip()


def preflight():
    if (
        not Path("/.dockerenv").is_file()
        or os.environ.get("ROSETTA_EOS_DHCP_CLIENT") != "1"
        or not all(
            interface_pair(i, peer)
            for i, peer in enumerate(("labmgmt0", "labdata0", "labaccess2", "labaccess3"))
        )
    ):
        raise ValueError("preflight")


def checksum(data):
    if len(data) & 1:
        data += b"\0"
    total = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    total = (total & 0xFFFF) + (total >> 16)
    total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def options(data):
    found = {}
    pos = 0
    while pos < len(data):
        code = data[pos]
        pos += 1
        if code == 255:
            break
        if code == 0:
            continue
        if pos >= len(data):
            return None
        size = data[pos]
        pos += 1
        if pos + size > len(data) or code in found:
            return None
        found[code] = data[pos : pos + size]
        pos += size
    return found


def parse_client(frame):
    if len(frame) < 14 + 20 + 8 + 240 or frame[12:14] != b"\x08\x00":
        return None
    ip = frame[14:]
    ihl = (ip[0] & 15) * 4
    if ip[0] >> 4 != 4 or ihl < 20 or len(ip) < ihl + 8 + 240 or ip[9] != 17:
        return None
    total = int.from_bytes(ip[2:4], "big")
    if total < ihl + 8 + 240 or total > len(ip) or checksum(ip[:ihl]) != 0:
        return None
    udp = ip[ihl:total]
    if int.from_bytes(udp[:2], "big") != 68 or int.from_bytes(udp[2:4], "big") != 67:
        return None
    if int.from_bytes(udp[4:6], "big") != len(udp) or udp[8 + 236 : 8 + 240] != MAGIC:
        return None
    bootp = udp[8:]
    if bootp[0:3] != b"\x01\x01\x06" or bootp[24:28] != bytes(4) or frame[6:12] != bootp[28:34]:
        return None
    opts = options(bootp[240:])
    if opts is None:
        return None
    msg = opts.get(53)
    if msg not in (b"\x01", b"\x03", b"\x04"):
        return None
    return {
        "type": msg[0],
        "xid": int.from_bytes(bootp[4:8], "big"),
        "chaddr": bootp[28:34],
        "server": opts.get(54),
        "requested": opts.get(50),
    }


def lease(stage):
    return bytes((192, 0, 2, 10 if stage == 0 else 20))


def reply_packet(local_mac, client_mac, xid, address, message_type):
    yiaddr = address if message_type == 2 or message_type == 5 else b"\0" * 4
    bootp = struct.pack(
        "!BBBBIHH4s4s4s4s16s64s128s",
        2,
        1,
        6,
        0,
        xid,
        0,
        0x8000,
        b"\0" * 4,
        yiaddr,
        b"\0" * 4,
        b"\0" * 4,
        client_mac + b"\0" * 10,
        b"\0" * 64,
        b"\0" * 128,
    )
    opts = MAGIC + b"\x35\x01" + bytes((message_type,)) + b"\x36\x04" + SERVER_IP
    if message_type in (2, 5):
        opts += b"\x33\x04\x00\x00\x01\x2c\x01\x04\xff\xff\xff\x00"
    opts += b"\xff"
    payload = (bootp + opts).ljust(300, b"\0")
    udp = struct.pack("!HHHH", 67, 68, 8 + len(payload), 0) + payload
    ip = struct.pack(
        "!BBHHHBBH4s4s",
        0x45,
        0,
        20 + len(udp),
        xid & 0xFFFF,
        0,
        64,
        17,
        0,
        SERVER_IP,
        BROADCAST_IP,
    )
    ip = ip[:10] + struct.pack("!H", checksum(ip)) + ip[12:]
    return BROADCAST_MAC + local_mac + b"\x08\x00" + ip + udp


def arp_reply(frame, local_mac):
    if (
        len(frame) < 42
        or frame[12:14] != b"\x08\x06"
        or frame[14:22] != b"\x00\x01\x08\x00\x06\x04\x00\x01"
        or frame[38:42] != SERVER_IP
    ):
        return None
    sender_mac, sender_ip = frame[22:28], frame[28:32]
    body = (
        struct.pack("!HHBBH", 1, 0x0800, 6, 4, 2) + local_mac + SERVER_IP + sender_mac + sender_ip
    )
    return sender_mac + local_mac + b"\x08\x06" + body


def run(stage, sock, local_mac):
    counts = {"discover": 0, "offer": 0, "request": 0, "ack": 0, "decline": 0}
    seen = {}
    ack_time = None
    transmissions = 0
    deadline = time.monotonic() + LISTEN_SECONDS
    while time.monotonic() < deadline and transmissions < PACKET_LIMIT:
        if ack_time is not None and time.monotonic() >= ack_time + 5.0:
            break
        wait = min(0.2, max(0.0, deadline - time.monotonic()))
        ready, _, _ = select.select([sock], [], [], wait)
        if not ready:
            continue
        frame = sock.recv(2048)
        arp = arp_reply(frame, local_mac)
        if arp and transmissions < PACKET_LIMIT:
            sock.send(arp)
            transmissions += 1
            continue
        parsed = parse_client(frame)
        if parsed is None:
            continue
        key = (parsed["xid"], parsed["chaddr"])
        if parsed["type"] == 1:
            counts["discover"] += 1
            seen[key] = lease(stage)
            if transmissions < PACKET_LIMIT:
                sock.send(reply_packet(local_mac, key[1], key[0], seen[key], 2))
                counts["offer"] += 1
                transmissions += 1
        elif parsed["type"] == 3:
            if counts["request"] >= PACKET_LIMIT:
                break
            counts["request"] += 1
            if (
                parsed["server"] == SERVER_IP
                and key in seen
                and parsed["requested"] == seen[key]
                and transmissions < PACKET_LIMIT
            ):
                sock.send(reply_packet(local_mac, key[1], key[0], seen[key], 5))
                counts["ack"] += 1
                transmissions += 1
                ack_time = time.monotonic()
        elif parsed["type"] == 4:
            if (
                parsed["server"] == SERVER_IP
                and parsed["requested"] == lease(stage)
                and any(mac == key[1] for _, mac in seen)
                and counts["decline"] < PACKET_LIMIT
            ):
                counts["decline"] += 1
    return counts


def serve(stage):
    if type(stage) is not int or stage not in (0, 1):
        raise ValueError("stage")
    preflight()
    local_mac = bytes.fromhex(
        Path("/sys/class/net/" + CLIENT_IF + "/address").read_text().strip().replace(":", "")
    )
    if len(local_mac) != 6:
        raise ValueError("interface")
    sock = socket.socket(AF_PACKET, socket.SOCK_RAW, 0)
    try:
        sock.setsockopt(263, 23, 1)  # SOL_PACKET, PACKET_IGNORE_OUTGOING
        sock.bind((CLIENT_IF, 3))
        print("READY", flush=True)
        return run(stage, sock, local_mac)
    finally:
        sock.close()


if __name__ == "__main__":
    try:
        result = serve(int(sys.argv[1]))
        print(json.dumps(result, separators=(",", ":")))
    except Exception:
        # Do not expose exception text, packet data, or guest-specific details.
        print(json.dumps({"discover": 0, "offer": 0, "request": 0, "ack": 0, "decline": 0}))
        sys.exit(1)
