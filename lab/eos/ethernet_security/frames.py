"""Count only fixed synthetic Ethernet frames on private cEOS veth peers."""

import json
import os
import select
import socket
import time
from pathlib import Path

PORTS = ("labsw2", "labsw3")
SOURCE_MACS = {
    "first": bytes.fromhex("0200000073a1"),
    "second": bytes.fromhex("0200000073b2"),
    "third": bytes.fromhex("0200000073c3"),
    "repeat_first": bytes.fromhex("0200000073a1"),
}
DESTINATION = bytes.fromhex("ffffffffffff")
ETHERTYPE = bytes.fromhex("88b5")
COUNT = 4


def check_peers():
    root = Path("/sys/class/net")
    if os.environ.get("ROSETTA_EOS_SWITCH") != "1" or not Path("/.dockerenv").exists():
        raise RuntimeError("isolated cEOS lab required")
    for number, name in enumerate(PORTS, 2):
        physical = root / f"eth{number}"
        endpoint = root / name
        if (physical / "ifindex").read_text() != (endpoint / "iflink").read_text():
            raise RuntimeError("private peer mismatch")
        if (physical / "iflink").read_text() != (endpoint / "ifindex").read_text():
            raise RuntimeError("private peer mismatch")


def measure():
    check_peers()
    tx = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
    rx = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
    try:
        tx.bind((PORTS[0], 0))
        rx.bind((PORTS[1], 0))

        marker = b"ROSETTA-PORTSEC-" + os.urandom(16)
        expected = {}
        counts = {name: set() for name in SOURCE_MACS}
        unexpected = 0

        for phase, source in SOURCE_MACS.items():
            for sequence in range(COUNT):
                payload = marker + phase.encode("ascii") + bytes((sequence,)) + bytes(24)
                frame = DESTINATION + source + ETHERTYPE + payload
                expected[frame] = (phase, sequence)
                if tx.send(frame) != len(frame):
                    raise RuntimeError("short transmission")
                time.sleep(0.01)
            time.sleep(1.0)

        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            ready, _, _ = select.select([rx], [], [], max(0, deadline - time.monotonic()))
            if not ready:
                break
            data, address = rx.recvfrom(512)
            if address[2] == socket.PACKET_OUTGOING:
                continue
            if len(data) < 14 or data[12:14] != ETHERTYPE or marker not in data:
                continue
            match = expected.get(data)
            if match is None:
                unexpected += 1
                continue
            phase, sequence = match
            if sequence in counts[phase]:
                unexpected += 1
            else:
                counts[phase].add(sequence)

        return {
            "first": min(COUNT, len(counts["first"])),
            "second": min(COUNT, len(counts["second"])),
            "third": min(COUNT, len(counts["third"])),
            "repeat_first": min(COUNT, len(counts["repeat_first"])),
            "unexpected": unexpected,
        }
    finally:
        tx.close()
        rx.close()


if __name__ == "__main__":
    print(json.dumps(measure()))
