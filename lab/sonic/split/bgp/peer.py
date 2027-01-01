"""Fixed iBGP speaker for two documentation prefixes on the guest-only Ethernet pair."""

import ipaddress
import json
import socket
import struct
import sys
import time

from peer_worker import BgpError, encode_message, recv_message

TRANSPORT = {
    "ls": ("192.0.2.106", "192.0.2.105", "192.0.2.106"),
    4: ("192.0.2.102", "192.0.2.101", "192.0.2.102"),
    6: ("2001:db8:1::2", "2001:db8:1::1", "192.0.2.103"),
}
DESTINATIONS = {4: "203.0.113.0/24", 6: "2001:db8:44::/64"}
AFI = {4: 1, 6: 2, "ls": 16388}
SAFI = {4: 133, 6: 133, "ls": 71}
ASN = 64512


def opening(version):
    capability = struct.pack("!BBBBHBB", 2, 6, 1, 4, AFI[version], 0, SAFI[version])
    rid = ipaddress.ip_address(TRANSPORT[version][2]).packed
    return encode_message(1, struct.pack("!BHH4sB", 4, ASN, 90, rid, len(capability)) + capability)


def update(version, withdraw):
    network = ipaddress.ip_network(DESTINATIONS[version])
    # Destination component, zero IPv6 offset, TCP and destination port 443.
    component = bytes([1, network.prefixlen]) + (b"\0" if version == 6 else b"")
    component += network.network_address.packed[: network.prefixlen // 8]
    component += bytes.fromhex("03 81 06 05 91 01 bb")
    nlri = bytes([len(component)]) + component
    family = struct.pack("!HB", AFI[version], SAFI[version])
    # No redirect, rate or discard action. Observe the BGP table only.
    if withdraw:
        value = family + nlri
        attributes = bytes([128, 15, len(value)]) + value
    else:
        value = family + b"\x00\x00" + nlri
        attributes = bytes.fromhex("40 01 01 00 40 02 00 40 05 04 00 00 00 64")
        attributes += bytes([128, 14, len(value)]) + value
    return encode_message(2, struct.pack("!HH", 0, len(attributes)) + attributes)


def connect(version):
    source, target, _ = TRANSPORT[version]
    for _ in range(12):
        sock = socket.socket(socket.AF_INET6 if version == 6 else socket.AF_INET)
        sock.settimeout(6)
        try:
            sock.bind((source, 0))
            sock.connect((target, 179))
            sock.sendall(opening(version))
            kind, data = recv_message(sock)
        except (OSError, BgpError):
            sock.close()
            time.sleep(0.4)
            continue
        capability = struct.pack("!BBHBB", 1, 4, AFI[version], 0, SAFI[version])
        if kind != 1 or data[:3] != struct.pack("!BH", 4, ASN) or capability not in data[10:]:
            raise ValueError("missing-family")
        sock.sendall(encode_message(4))
        if recv_message(sock)[0] != 4:
            raise ValueError("missing-keepalive")
        return sock
    raise ValueError("connection-failed")


def serve():
    sessions = {}
    try:
        for version in (4, 6):
            sessions[version] = connect(version)
        try:
            sessions["ls"] = connect("ls")
            ls = "negotiated"
        except (OSError, ValueError, BgpError) as exc:
            ls = type(exc).__name__
        print(json.dumps({"negotiated": [4, 6], "link_state": ls}), flush=True)
        for line in sys.stdin:
            command = line.strip()
            if command == "finish":
                break
            for version in (4, 6):
                sock = sessions[version]
                sock.sendall(encode_message(4))
                if command == "announce" or command == f"withdraw-{version}":
                    sock.sendall(update(version, command != "announce"))
            print(json.dumps({"sent": command}), flush=True)
    except (OSError, ValueError, RuntimeError) as exc:
        reason = str(exc)
        print(
            json.dumps(
                {
                    "error": reason
                    if reason in ("connection-failed", "missing-family", "missing-keepalive")
                    else type(exc).__name__,
                    "negotiated": [v for v in (4, 6) if v in sessions],
                }
            ),
            flush=True,
        )
    finally:
        for sock in sessions.values():
            sock.close()


if __name__ == "__main__":
    serve()
