"""Count outgoing LLDP multicast frames on the fixed private cEOS link."""

import json
import select
import socket
import time

DEVICE = "eth1"
LLDP_DEST = bytes.fromhex("0180c200000e")
LLDP_TYPE = b"\x88\xcc"
WINDOW = 12


def ttl(frame):
    if len(frame) < 16 or frame[:6] != LLDP_DEST or frame[12:14] != LLDP_TYPE:
        return None
    pos = 14
    while pos + 2 <= len(frame):
        header = int.from_bytes(frame[pos : pos + 2], "big")
        kind, size = header >> 9, header & 0x1FF
        pos += 2
        if pos + size > len(frame):
            return None
        if kind == 3 and size == 2:
            return int.from_bytes(frame[pos : pos + size], "big")
        if kind == 0:
            return None
        pos += size
    return None


def main():
    counts, ttls = 0, set()
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as sock:
        sock.bind((DEVICE, 0))
        deadline = time.monotonic() + WINDOW
        while time.monotonic() < deadline:
            ready, _, _ = select.select(
                [sock], [], [], max(0.0, min(0.5, deadline - time.monotonic()))
            )
            if not ready:
                continue
            frame, address = sock.recvfrom(2048)
            if len(address) > 2 and address[2] == socket.PACKET_OUTGOING:
                value = ttl(frame)
                if value is not None:
                    counts += 1
                    ttls.add(value)
    print(json.dumps({"frames": counts, "ttls": sorted(ttls)}))


if __name__ == "__main__":
    main()
