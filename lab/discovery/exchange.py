"""Observe a fixed discovery peer on one private link inside a disposable guest."""

import socket
import struct
import subprocess
import time

if __package__:
    from . import cdp
else:
    import cdp

CDP = bytes.fromhex("01000ccccccc")
LLDP = bytes.fromhex("0180c200000e")
HOLD = 18


def control(*args):
    result = subprocess.run(
        ["lldpcli", "-f", "keyvalue", *args],
        capture_output=True,
        check=True,
        timeout=8,
        text=True,
    )
    return result.stdout.splitlines()


def peer_seen(port, version):
    rows = control("show", "neighbors", "details")
    prefix = f"lldp.{port}."
    required = [
        f"via=CDPv{version}",
        "chassis.name=peer-lab",
        "port.ifname=Ethernet1",
        f"port.ttl={HOLD}",
    ]
    if not any(line.startswith(prefix) for line in rows):
        return False
    if not all(rows.count(prefix + key) == 1 for key in required):
        raise ValueError("Unexpected discovery neighbor")
    return True


def listen(sock, mac, port, seconds):
    deadline = time.monotonic() + seconds
    seen = {"lldp": 0, "v1": 0, "v2": 0, "hold": 0}
    for _ in range(512):
        left = deadline - time.monotonic()
        if left <= 0:
            break
        sock.settimeout(left)
        try:
            data, addr = sock.recvfrom(2048)
        except socket.timeout:
            break
        if addr[2] == socket.PACKET_OUTGOING or data[6:12] != mac:
            continue
        if data[:6] == LLDP and data[12:14] == b"\x88\xcc":
            seen["lldp"] += 1
        if data[:6] == CDP:
            ad = cdp.decode(data)
            if ad["ttl"] == 0:  # A stopped process may send a withdrawal.
                continue
            if ad["port"] != port or (seen["hold"] and ad["ttl"] != seen["hold"]):
                raise ValueError("Unexpected discovery advertisement")
            seen[f"v{ad['version']}"] += 1
            seen["hold"] = ad["ttl"]
    else:
        raise ValueError("Traffic exceeds the isolated fixture")
    return seen


def observe(port, peer, mac, version, *, expiry):
    """Include an LLDP positive control, a CDP stimulus and optional aging."""
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as sock:
        sock.bind((peer, 0))
        for dest in (CDP, LLDP):
            member = struct.pack("=IHH8s", socket.if_nametoindex(peer), 0, 6, dest)
            sock.setsockopt(263, 1, member)  # Linux SOL_PACKET, PACKET_ADD_MEMBERSHIP
        control("update")
        before = listen(sock, mac, port, 2.5)
        packet = cdp.encode(version, HOLD)
        for _ in range(3):
            if sock.send(packet) != len(packet):
                raise ValueError("Incomplete discovery frame")
            time.sleep(0.4)
        sent = time.monotonic()
        control("update")
        after = listen(sock, mac, port, 3.5)
        learned = peer_seen(port, version)
        result = {"before": before, "after": after, "learned": learned}
        if expiry:
            time.sleep(max(0, sent + HOLD + 4 - time.monotonic()))
            result["age_seconds"] = int(time.monotonic() - sent)
            result["still_present"] = peer_seen(port, version)
        return result
