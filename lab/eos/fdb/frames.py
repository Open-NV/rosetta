"""Count only synthetic fixed Ethernet frames on private veth peers inside one cEOS lab."""

import json
import os
import select
import socket
import time
from pathlib import Path

TARGETS = {
    "unicast": "020000000314",
    "multicast": "030000000314",
    "control": "0300000009aa",
    "ipv4-mapped": "01005e400301",
    "ipv6-mapped": "3333ff000314",
}
ENDPOINTS = ("labsw2", "labsw3", "labsw4", "labsw5", "labsw6")
COUNT = 4


def peers():
    root = Path("/sys/class/net")
    if os.environ.get("ROSETTA_EOS_SWITCH") != "1" or not Path("/.dockerenv").exists():
        raise RuntimeError("isolated lab required")
    for number, name in enumerate(ENDPOINTS, 2):
        physical = root / ("eth%d" % number)
        if (physical / "ifindex").read_text() != (root / name / "iflink").read_text():
            raise RuntimeError("private peer mismatch")
        if (physical / "iflink").read_text() != (root / name / "ifindex").read_text():
            raise RuntimeError("private peer mismatch")


def measure():
    peers()
    sockets = {}
    try:
        for name in ENDPOINTS:
            sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
            sockets[name] = sock
            sock.bind((name, 0))
        tx = sockets[ENDPOINTS[0]]
        rx = {sockets[name]: name for name in ENDPOINTS[1:]}
        observed = {key: {port: set() for port in rx.values()} for key in TARGETS}
        unexpected = 0
        marker = b"ROSETTA-FDB-" + os.urandom(16)
        frames = {}
        for seq in range(COUNT):
            for key, dest in TARGETS.items():
                frame = bytes.fromhex(dest + "02000000000288b5") + marker + bytes([seq]) + bytes(32)
                frames[frame] = (key, seq)
                if tx.send(frame) != len(frame):
                    raise RuntimeError("short transmission")
                time.sleep(0.02)
        end = time.monotonic() + 1.25
        while time.monotonic() < end:
            for sock in select.select(list(rx), [], [], max(0, end - time.monotonic()))[0]:
                data, info = sock.recvfrom(256)
                if info[2] == socket.PACKET_OUTGOING or marker not in data:
                    continue
                if data not in frames:
                    unexpected += 1
                    continue
                key, seq = frames[data]
                prior = observed[key][rx[sock]]
                if seq in prior:
                    unexpected += 1
                prior.add(seq)
        return {
            "sent_per_target": COUNT,
            "unexpected": unexpected,
            "received": {
                key: [len(hits[name]) for name in ENDPOINTS[1:]] for key, hits in observed.items()
            },
        }
    finally:
        for sock in sockets.values():
            sock.close()


if __name__ == "__main__":
    print(json.dumps(measure()))
