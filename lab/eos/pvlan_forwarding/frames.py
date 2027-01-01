"""Send marked Ethernet frames only between the private cEOS veth peers."""

import json
import os
import select
import socket
import time
from pathlib import Path

PORTS = {"isolated_a": "labsw2", "isolated_b": "labsw3", "primary": "labsw4"}
DEST = bytes.fromhex("ffffffffffff")
TYPE = bytes.fromhex("88b5")


def check_peers():
    root = Path("/sys/class/net")
    if os.environ.get("ROSETTA_EOS_SWITCH") != "1" or not Path("/.dockerenv").exists():
        raise RuntimeError("isolated cEOS guest required")
    for index, name in enumerate(PORTS.values(), 2):
        if (root / f"eth{index}/ifindex").read_text() != (root / f"{name}/iflink").read_text():
            raise RuntimeError("private peer mismatch")


def send_count(tx, rx, source, phase):
    marker = b"ROSETTA-PVLAN-" + os.urandom(12) + phase.encode("ascii")
    expected = set()
    for seq in range(8):
        frame = DEST + source + TYPE + marker + bytes((seq,)) + bytes(24)
        expected.add(frame)
        tx.send(frame)
        time.sleep(0.01)
    received = set()
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        ready, _, _ = select.select([rx], [], [], max(0, deadline - time.monotonic()))
        if not ready:
            break
        data, addr = rx.recvfrom(512)
        if addr[2] != socket.PACKET_OUTGOING and data in expected:
            received.add(data)
    return len(received)


def measure():
    check_peers()
    a = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
    b = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
    c = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
    try:
        a.bind((PORTS["isolated_a"], 0))
        b.bind((PORTS["isolated_b"], 0))
        c.bind((PORTS["primary"], 0))
        mac_a = bytes.fromhex("02000000a101")
        mac_b = bytes.fromhex("02000000b202")
        mac_c = bytes.fromhex("02000000c303")
        return {
            "isolated_a_to_b": send_count(a, b, mac_a, "a-to-b"),
            "isolated_b_to_a": send_count(b, a, mac_b, "b-to-a"),
            "isolated_a_to_primary": send_count(a, c, mac_a, "a-to-primary"),
            "primary_to_isolated_a": send_count(c, a, mac_c, "primary-to-a"),
        }
    finally:
        a.close()
        b.close()
        c.close()


if __name__ == "__main__":
    print(json.dumps(measure(), sort_keys=True))
