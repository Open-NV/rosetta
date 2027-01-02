"""Count bounded EOS discovery frames arriving on the private peer link."""

import json
import select
import socket
import sys
import time

if __package__:
    from lab.discovery.cdp import decode

DEVICE = "labdata0"
LLDP_DEST = bytes.fromhex("0180c200000e")
CDP_DEST = bytes.fromhex("01000ccccccc")
LLDP_TYPE = b"\x88\xcc"
WINDOW = 12
MAX_FRAMES = 100


def protocol(frame):
    if len(frame) < 14:
        return None
    if frame[:6] == LLDP_DEST and frame[12:14] == LLDP_TYPE and lldp_ttl(frame) > 0:
        return "lldp"
    if frame[:6] == CDP_DEST:
        try:
            if decode(frame)["ttl"] > 0:
                return "cdp"
        except ValueError:
            return None
    return None


def lldp_ttl(frame):
    if len(frame) < 16 or frame[12:14] != LLDP_TYPE:
        return 0
    pos = 14
    while pos + 2 <= len(frame):
        header = int.from_bytes(frame[pos : pos + 2], "big")
        kind, size = header >> 9, header & 0x1FF
        pos += 2
        if pos + size > len(frame):
            return 0
        if kind == 3 and size == 2:
            return int.from_bytes(frame[pos : pos + size], "big")
        if kind == 0:
            return 0
        pos += size
    return 0


def main():
    counts = {"lldp": 0, "cdp": 0}
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as sock:
        sock.bind((DEVICE, 0))
        deadline = time.monotonic() + (70 if sys.argv[1:] == ["enabled"] else WINDOW)
        while time.monotonic() < deadline:
            ready, _, _ = select.select(
                [sock], [], [], min(0.5, max(0.0, deadline - time.monotonic()))
            )
            if not ready:
                continue
            frame, address = sock.recvfrom(2048)
            if len(address) > 2 and address[2] == socket.PACKET_OUTGOING:
                continue
            kind = protocol(frame)
            if kind is not None:
                counts[kind] = min(MAX_FRAMES, counts[kind] + 1)
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
