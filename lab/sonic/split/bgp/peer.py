"""Fixed iBGP speaker for two documentation prefixes on the guest-only Ethernet pair."""

import ipaddress
import json
import select
import socket
import struct
import sys
import time

if __package__:
    from lab.eos.peer.peer_worker import BgpError, encode_message, recv_message
else:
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


def topology(payload):
    """Decode just the RFC 9552 type, protocol and domain ID on the fixed peer."""
    if len(payload) < 4 or payload[:2] != b"\0\0":
        raise ValueError("unexpected UPDATE")
    size = int.from_bytes(payload[2:4], "big")
    if size != len(payload) - 4:
        raise ValueError("unexpected path attributes")
    data = payload[4:]
    while data:
        if len(data) < 3:
            raise ValueError("missing attribute")
        flags, code = data[:2]
        start = 4 if flags & 16 else 3
        end = start + int.from_bytes(data[2:start], "big")
        if end > len(data):
            raise ValueError("incomplete attribute")
        attr, data = data[start:end], data[end:]
        if code not in (14, 15):
            continue
        if attr[:3] != struct.pack("!HB", 16388, 71):
            raise ValueError("unexpected address family")
        if code == 14 and len(attr) < 5:
            raise ValueError("missing next hop")
        offset = 3 if code == 15 else 5 + attr[3]
        if offset > len(attr):
            raise ValueError("missing next hop")
        entries = attr[offset:]
        while entries:
            if len(entries) < 4:
                raise ValueError("missing topology header")
            kind, length = struct.unpack("!HH", entries[:4])
            if length < 9 or length + 4 > len(entries):
                raise ValueError("incomplete topology entry")
            key = entries[: length + 4]
            yield code == 14, kind, key[4], int.from_bytes(key[5:13], "big"), key
            entries = entries[length + 4 :]


def collect(sock, active, stage):
    """Match withdrawals on all NLRI bytes and retain only aggregate counts."""
    result = {"events": [], "stage": stage}
    deadline = time.monotonic() + (1 if stage == "baseline" else 8)
    while time.monotonic() < deadline:
        if not select.select([sock], [], [], 0.4)[0]:
            if result["events"] and (stage == "export" or not active):
                break
            continue
        kind, raw = recv_message(sock)
        if kind == 4:
            continue
        if kind != 2:
            raise ValueError("session ended")
        for add, kind, protocol, identifier, key in topology(raw):
            if add:
                active.add(key)
            else:
                active.remove(key)
            result["events"].append(["add" if add else "remove", kind, protocol, identifier])
    result["active"] = len(active)
    return result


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
        active = set()
        for line in sys.stdin:
            command = line.strip()
            if command in ("baseline", "export", "remove"):
                sessions["ls"].sendall(encode_message(4))
                print(json.dumps(collect(sessions["ls"], active, command)), flush=True)
                continue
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
