"""Bounded synthetic DHCPv4 relay observation for an isolated cEOS guest."""

import ipaddress
import json
import os
import select
import socket
import struct
import sys
import time
from pathlib import Path

CLIENT_IF = "labaccess2"
UPSTREAM_IF = "labaccess3"
CLIENT_MAC = bytes.fromhex("02000000a502")
SERVER_MAC = bytes.fromhex("02000000a503")
CLIENT_IP = ipaddress.IPv4Address("0.0.0.0").packed
BROADCAST_IP = ipaddress.IPv4Address("255.255.255.255").packed
HELPER_IP = ipaddress.IPv4Address("203.0.113.2").packed
PRIMARY = ipaddress.IPv4Address("192.0.2.1").packed
SECONDARY = ipaddress.IPv4Address("198.51.100.1").packed
UPSTREAM = ipaddress.IPv4Address("203.0.113.1").packed
MAGIC = b"\x63\x82\x53\x63"
RETRIES = 7
RETRY_INTERVAL = 2.0
DEADLINE = 17.0


def checksum(data):
    if len(data) & 1:
        data += b"\0"
    total = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    total = (total & 0xFFFF) + (total >> 16)
    total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def interface_pair(number, peer):
    root = Path("/sys/class/net")
    a, b = root / ("eth%d" % number), root / peer
    return (a / "iflink").read_text().strip() == (b / "ifindex").read_text().strip() and (
        b / "iflink"
    ).read_text().strip() == (a / "ifindex").read_text().strip()


def preflight():
    if (
        not Path("/.dockerenv").is_file()
        or os.environ.get("ROSETTA_EOS_SMART_RELAY") != "1"
        # The host independently verifies Docker network mode "none". Verify
        # the actual peer of every external-facing EOS port inside that namespace.
        or not all(
            interface_pair(i, peer)
            for i, peer in enumerate(("labmgmt0", "labdata0", CLIENT_IF, UPSTREAM_IF))
        )
    ):
        raise ValueError("preflight")


def discover(xid, secs=0, chaddr=CLIENT_MAC):
    bootp = struct.pack(
        "!BBBBIHH4s4s4s4s16s64s128s",
        1,
        1,
        6,
        0,
        xid,
        secs,
        0x8000,
        b"\0" * 4,
        b"\0" * 4,
        b"\0" * 4,
        b"\0" * 4,
        chaddr + b"\0" * 10,
        b"\0" * 64,
        b"\0" * 128,
    )
    payload = bootp + MAGIC + b"\x35\x01\x01\xff"
    payload += b"\0" * max(0, 300 - len(payload))
    udp = struct.pack("!HHHH", 68, 67, 8 + len(payload), 0) + payload
    total = 20 + len(udp)
    header = struct.pack(
        "!BBHHHBBH4s4s", 0x45, 0, total, xid & 0xFFFF, 0, 64, 17, 0, CLIENT_IP, BROADCAST_IP
    )
    header = header[:10] + struct.pack("!H", checksum(header)) + header[12:]
    return b"\xff" * 6 + chaddr + b"\x08\x00" + header + udp


def arp_reply(router_mac, local_mac=SERVER_MAC):
    body = struct.pack("!HHBBH", 1, 0x0800, 6, 4, 2) + local_mac + HELPER_IP + router_mac + UPSTREAM
    return router_mac + local_mac + b"\x08\x06" + body


def arp_request(local_mac, target_ip):
    body = struct.pack("!HHBBH", 1, 0x0800, 6, 4, 1) + local_mac + HELPER_IP + b"\0" * 6 + target_ip
    return b"\xff" * 6 + local_mac + b"\x08\x06" + body


def parse_forward(frame, router_mac, xid, local_mac=SERVER_MAC, chaddr=CLIENT_MAC, secs=0):
    if (
        len(frame) < 14 + 20 + 8 + 240
        or frame[:6] != local_mac
        or frame[6:12] != router_mac
        or frame[12:14] != b"\x08\x00"
    ):
        return None
    ip = frame[14:]
    ihl = (ip[0] & 15) * 4
    if (
        ip[0] >> 4 != 4
        or ihl < 20
        or len(ip) < ihl + 8 + 240
        or ip[9] != 17
        or checksum(ip[:ihl]) != 0
    ):
        return None
    total = int.from_bytes(ip[2:4], "big")
    if (
        total < ihl + 8 + 240
        or total > len(ip)
        or ip[12:16] not in (PRIMARY, SECONDARY, UPSTREAM)
        or ip[16:20] != HELPER_IP
    ):
        return None
    udp = ip[ihl:total]
    if int.from_bytes(udp[:2], "big") != 67 or int.from_bytes(udp[2:4], "big") != 67:
        return None
    size = int.from_bytes(udp[4:6], "big")
    bootp = udp[8:]
    if (
        size != len(udp)
        or size < 8 + 244
        or bootp[:3] != b"\x01\x01\x06"
        or int.from_bytes(bootp[4:8], "big") != xid
    ):
        return None
    if (
        int.from_bytes(bootp[8:10], "big") != secs
        or bootp[28:34] != chaddr
        or bootp[236:243] != MAGIC + b"\x35\x01\x01"
    ):
        return None
    return (
        "primary"
        if bootp[24:28] == PRIMARY
        else "secondary"
        if bootp[24:28] == SECONDARY
        else "unexpected"
    )


def observe(stage):
    if type(stage) is not int or not 0 <= stage <= 4:
        raise ValueError("stage")
    preflight()
    xid = 0x524F5300 + stage
    chaddr = bytes((2, 0, 0, 0, 0xA5, stage + 2))
    client = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0)
    upstream = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0)
    try:
        local_mac = bytes.fromhex(
            Path("/sys/class/net/" + UPSTREAM_IF + "/address").read_text().strip().replace(":", "")
        )
        if len(local_mac) != 6:
            raise ValueError("interface")
        for sock, name in ((client, CLIENT_IF), (upstream, UPSTREAM_IF)):
            sock.setsockopt(263, 23, 1)
            sock.bind((name, 3))
        router_mac = None
        upstream.send(arp_request(local_mac, UPSTREAM))
        rows = []
        gateways = {"primary": 0, "secondary": 0, "unexpected": 0}
        deadline = time.monotonic() + DEADLINE
        for retry in range(RETRIES):
            client.send(discover(xid, retry * 2, chaddr))
            forwarded = []
            until = min(deadline, time.monotonic() + RETRY_INTERVAL)
            while time.monotonic() < until:
                ready, _, _ = select.select(
                    [upstream], [], [], max(0, min(0.2, until - time.monotonic()))
                )
                if not ready:
                    continue
                frame = upstream.recv(2048)
                if len(frame) >= 42 and frame[12:14] == b"\x08\x06":
                    opcode = frame[20:22]
                    if (
                        frame[28:32] != UPSTREAM
                        or frame[22:28] != frame[6:12]
                        or frame[38:42] != HELPER_IP
                    ):
                        continue
                    if opcode == b"\0\x02" and frame[32:38] == local_mac:
                        router_mac = frame[22:28]
                    elif opcode == b"\0\x01":
                        router_mac = frame[22:28]
                        upstream.send(arp_reply(router_mac, local_mac))
                    continue
                if router_mac is None:
                    continue
                classification = parse_forward(frame, router_mac, xid, local_mac, chaddr, retry * 2)
                if classification:
                    if len(forwarded) >= 8:
                        raise ValueError("excess forwarding")
                    forwarded.append(classification)
                    gateways[classification] += 1
            rows.append({"sent": 1, "forwarded": forwarded})
            if time.monotonic() >= deadline:
                break
        return {"resolved": router_mac is not None, "sends": rows, "gateways": gateways}
    finally:
        client.close()
        upstream.close()


if __name__ == "__main__":
    try:
        print(json.dumps(observe(int(sys.argv[1])), separators=(",", ":")))
    except Exception as exc:
        # Only a category and a source line may leave this guest on error.
        tb = exc.__traceback__
        while tb.tb_next and tb.tb_next.tb_frame.f_code.co_filename == "<stdin>":
            tb = tb.tb_next
        print(
            json.dumps(
                {"error": "io" if isinstance(exc, OSError) else "worker", "line": tb.tb_lineno}
            )
        )
        sys.exit(1)
