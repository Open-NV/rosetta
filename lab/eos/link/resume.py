"""Three fixed zero-time 802.3x resume frames on the private cEOS veth only."""

import json
import socket
import time
from pathlib import Path


def observe():
    data = Path("/sys/class/net/labdata0")
    other = int((data / "iflink").read_text())
    port = socket.if_indextoname(other)
    if port not in {"eth1", "et1"} or int(
        Path(f"/sys/class/net/{port}/iflink").read_text()
    ) != socket.if_nametoindex("labdata0"):
        raise ValueError("Expected the isolated Ethernet1 pair")
    frame = bytes.fromhex("0180c2000001 020000000046 8808 0001 0000") + bytes(42)
    with (
        socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x8808)) as rx,
        socket.socket(socket.AF_PACKET, socket.SOCK_RAW) as tx,
    ):
        rx.bind((port, 0))
        rx.settimeout(1)
        tx.bind(("labdata0", 0))
        seen = 0
        for _ in range(3):
            if tx.send(frame) != len(frame):
                raise ValueError("Truncated resume frame")
            try:
                payload, info = rx.recvfrom(96)
            except socket.timeout:
                continue
            if info[0] == port and info[2] != socket.PACKET_OUTGOING and payload == frame:
                seen += 1
            time.sleep(0.1)
    return {"transmitted": 3, "seen": seen, "pause_quanta": 0}


if __name__ == "__main__":
    print(json.dumps(observe()))
