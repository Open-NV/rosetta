"""Exchange discovery frames at the isolated peer end of the cEOS link."""

import json
import select
import socket
import sys
import time

DEVICE = "labdata0"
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


def beacon(phase):
    """Use a different locally administered neighbor on each trial step."""
    if phase not in (1, 2, 3, 4):
        raise ValueError("Unknown discovery phase")
    mac = bytes([2, 0, 0, 0, 4, phase])

    def tlv(kind, data):
        return ((kind << 9) | len(data)).to_bytes(2, "big") + data

    packet = LLDP_DEST + mac + LLDP_TYPE
    packet += tlv(1, bytes([4]) + mac) + tlv(2, bytes([5]) + b"Ethernet1")
    packet += tlv(3, bytes([0, 20])) + tlv(5, f"labpeer{phase}".encode("ascii"))
    return (packet + bytes(2)).ljust(60, bytes(1))


def main():
    counts, ttls = 0, set()
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as sock:
        sock.bind((DEVICE, 0))
        data = beacon(int(sys.argv[1]))
        next_beacon = time.monotonic()
        deadline = next_beacon + WINDOW
        while time.monotonic() < deadline:
            if time.monotonic() >= next_beacon:
                if sock.send(data) != len(data):
                    raise RuntimeError("Incomplete discovery frame")
                next_beacon += 3
            ready, _, _ = select.select(
                [sock], [], [], max(0.0, min(0.5, deadline - time.monotonic()))
            )
            if not ready:
                continue
            frame, address = sock.recvfrom(2048)
            if len(address) > 2 and address[2] != socket.PACKET_OUTGOING:
                value = ttl(frame)
                if value is not None:
                    counts += 1
                    ttls.add(value)
    print(json.dumps({"frames": counts, "ttls": sorted(ttls)}))


if __name__ == "__main__":
    main()
