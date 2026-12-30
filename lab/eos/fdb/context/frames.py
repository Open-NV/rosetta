"""Count fixed synthetic unicast frames across the private cEOS FDB veths."""

import json
import os
import select
import socket
import struct
import time
from pathlib import Path

ENDPOINTS = ("labsw2", "labsw3", "labsw4", "labsw5")
RECEIVERS = ENDPOINTS[1:]
TARGET = bytes.fromhex("020000000010")
CONTROL = bytes.fromhex("0200000000fe")
SOURCE = bytes.fromhex("020000000002")
ETHERTYPE = 0x88B5
COUNT = 4


def peers():
    root = Path("/sys/class/net")
    if os.environ.get("ROSETTA_EOS_SWITCH") != "1" or not Path("/.dockerenv").exists():
        raise RuntimeError("isolated cEOS lab required")
    for number, name in enumerate(ENDPOINTS, 2):
        physical = root / ("eth%d" % number)
        if (physical / "ifindex").read_text() != (root / name / "iflink").read_text():
            raise RuntimeError("private peer mismatch")
        if (physical / "iflink").read_text() != (root / name / "ifindex").read_text():
            raise RuntimeError("private peer mismatch")


def _frame(destination, marker, sequence, tagged):
    header = destination + SOURCE
    if tagged:
        header += b"\x81\x00\x00\x64"  # 802.1Q VLAN 100
    header += ETHERTYPE.to_bytes(2, "big")
    return header + marker + bytes((sequence,)) + bytes(32)


SOL_PACKET, PACKET_AUXDATA = 263, 8


def classify(data, ancillary):
    """Restore an offloaded tag and return the exact untagged reference and tag class."""
    for level, key, value in ancillary:
        if (level, key) == (SOL_PACKET, PACKET_AUXDATA):
            status, _, _, _, _, tci, tpid = struct.unpack_from("=IIIHHHH", value)
            if status & (1 << 4):
                tpid = tpid if status & (1 << 6) else 0x8100
                data = data[:12] + struct.pack("!HH", tpid, tci) + data[12:]
    if data[12:14] in (bytes.fromhex("8100"), bytes.fromhex("88a8")):
        kind = "vlan100" if data[12:16] == bytes.fromhex("81000064") else "other_tagged"
        return data[:12] + data[16:], kind
    return data, "untagged"


def measure():
    """Send exact and control destinations; count receiver and VLAN-tag class."""
    peers()
    sockets = {}
    try:
        for name in ENDPOINTS:
            sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
            sockets[name] = sock
            sock.bind((name, 0))
            sock.setsockopt(SOL_PACKET, PACKET_AUXDATA, 1)
        tx = sockets["labsw2"]
        rx = {sockets[name]: name for name in RECEIVERS}
        observed = {
            key: {
                name: {"untagged": set(), "vlan100": set(), "other_tagged": set()}
                for name in RECEIVERS
            }
            for key in ("target", "control")
        }
        unexpected = 0
        marker = b"ROSETTA-FDB-CONTEXT-" + os.urandom(12)
        packets = {}
        for sequence in range(COUNT):
            for key, destination in (("target", TARGET), ("control", CONTROL)):
                frame = _frame(destination, marker, sequence, False)
                packets[frame] = (key, sequence)
                if tx.send(frame) != len(frame):
                    raise RuntimeError("short frame transmission")
                time.sleep(0.02)
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            ready = select.select(list(rx), [], [], max(0, deadline - time.monotonic()))[0]
            for sock in ready:
                data, auxiliary, flags, info = sock.recvmsg(512, 128)
                if info[2] == socket.PACKET_OUTGOING or marker not in data:
                    continue
                data, kind = classify(data, auxiliary)
                if flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC) or data not in packets:
                    unexpected += 1
                    continue
                key, sequence = packets[data]
                seen = observed[key][rx[sock]][kind]
                if sequence in seen:
                    unexpected += 1
                seen.add(sequence)
        return {
            "sent_per_destination": COUNT,
            "unexpected": unexpected,
            "received": {
                key: {
                    name: {kind: len(sequences) for kind, sequences in ports[name].items()}
                    for name in RECEIVERS
                }
                for key, ports in observed.items()
            },
        }
    finally:
        for sock in sockets.values():
            sock.close()


if __name__ == "__main__":
    print(json.dumps(measure()))
