#!/usr/bin/env python3
"""Passively count validated CDPv2 frames on two private QEMU UDP links."""

import selectors
import socket
import struct
import sys
import time

WINDOW = 22
DESTINATION = bytes.fromhex("01000ccccccc")
LLC_SNAP = bytes.fromhex("aaaa0300000c2000")
LINKS = (
    (21701, 21711, bytes.fromhex("525400123456")),
    (21702, 21712, bytes.fromhex("525400123457")),
)
MAX_COUNT = 99


def checksum_valid(data, cisco_odd_byte=False):
    odd = len(data) % 2
    whole = data[:-1] if odd else data
    total = sum(struct.unpack("!" + "H" * (len(whole) // 2), whole))
    if odd:
        total += data[-1] if cisco_odd_byte else data[-1] << 8
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return total == 0xFFFF


def parse(frame, expected_mac):
    """Return TLV 4/5/6 presence for one valid untagged CDPv2 frame."""
    if not isinstance(frame, bytes) or len(frame) < 26:
        return None
    length = int.from_bytes(frame[12:14], "big")
    end = 14 + length
    if (
        frame[:6] != DESTINATION
        or frame[6:12] != expected_mac
        or not 12 <= length <= 1500
        or end > len(frame)
        or frame[14:22] != LLC_SNAP
    ):
        return None
    packet = frame[22:end]
    if len(packet) < 4 or packet[0] != 2 or not packet[1]:
        return None
    if not (checksum_valid(packet) or checksum_valid(packet, cisco_odd_byte=True)):
        return None
    kinds = set()
    pos = 4
    while pos < len(packet):
        if pos + 4 > len(packet):
            return None
        kind, tlv_length = struct.unpack_from("!HH", packet, pos)
        if tlv_length < 4 or pos + tlv_length > len(packet):
            return None
        if kind in (1, 3, 4, 5, 6) and (kind in kinds or tlv_length == 4):
            return None
        kinds.add(kind)
        pos += tlv_length
    if not {1, 3} <= kinds:
        return None
    return tuple(int(kind in kinds) for kind in (4, 5, 6))


def increment(counts, presence):
    values = (counts[0] + 1, *(counts[i + 1] + presence[i] for i in range(3)))
    if any(value > MAX_COUNT for value in values):
        raise OverflowError("CDP observation count exceeded 99")
    counts[:] = values


def observe():
    counts = [[0, 0, 0, 0], [0, 0, 0, 0]]
    with selectors.DefaultSelector() as selector:
        sockets = []
        try:
            for index, (port, _, _) in enumerate(LINKS):
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sockets.append(sock)
                sock.bind(("127.0.0.1", port))
                sock.setblocking(False)
                selector.register(sock, selectors.EVENT_READ, index)
            deadline = time.monotonic() + WINDOW
            while (remaining := deadline - time.monotonic()) > 0:
                for key, _ in selector.select(remaining):
                    index = key.data
                    _, expected_port, expected_mac = LINKS[index]
                    try:
                        frame, address = key.fileobj.recvfrom(2048)
                    except BlockingIOError:
                        continue
                    if address != ("127.0.0.1", expected_port):
                        continue
                    presence = parse(frame, expected_mac)
                    if presence is not None:
                        increment(counts[index], presence)
        finally:
            for sock in sockets:
                sock.close()
    return counts


def main():
    if len(sys.argv) != 1:
        return 2
    try:
        counts = observe()
    except (OSError, OverflowError):
        return 1
    print(" ".join(str(value) for link in counts for value in link))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
