"""Passively observe bounded inbound LLDP DCBX frames on the peer link."""

import json
import select
import socket
import time

DEVICE = "labdata0"
LLDP_DEST = bytes.fromhex("0180c200000e")
LLDP_TYPE = b"\x88\xcc"
WINDOW = 12
MAX_FRAMES = 100


def decode(frame):
    """Return the public DCBX summary for one valid LLDP Ethernet frame."""
    if len(frame) < 16 or frame[:6] != LLDP_DEST or frame[12:14] != LLDP_TYPE:
        return None

    pos = 14
    ttl_value = None
    apps = []
    pfc = None
    cee = False
    mandatory = 1
    seen_app = False
    found_end = False

    while pos + 2 <= len(frame):
        header = int.from_bytes(frame[pos : pos + 2], "big")
        kind, size = header >> 9, header & 0x1FF
        pos += 2
        end = pos + size
        if end > len(frame):
            return None
        value = frame[pos:end]

        if mandatory <= 3:
            if kind != mandatory or (mandatory < 3 and size < 2):
                return None
            mandatory += 1
        elif kind in (1, 2, 3):
            return None

        if kind == 0:
            if size != 0:
                return None
            found_end = True
            break
        if kind == 3:
            if size != 2 or ttl_value is not None:
                return None
            ttl_value = int.from_bytes(value, "big")
        elif kind == 127 and size >= 4:
            oui, subtype = value[:3], value[3]
            if oui == b"\x00\x80\xc2" and subtype == 12:
                # IEEE 802.1Qaz APP: one reserved octet followed by 3-octet entries.
                if seen_app or size < 5 or (size - 5) % 3:
                    return None
                seen_app = True
                for offset in range(5, size, 3):
                    priority_selector = value[offset]
                    priority = priority_selector >> 5
                    selector = priority_selector & 0x07
                    protocol_id = int.from_bytes(value[offset + 1 : offset + 3], "big")
                    apps.append([selector, protocol_id, priority])
            elif oui == b"\x00\x80\xc2" and subtype == 11:
                # PFC capability and enable vector follow the OUI and subtype.
                if size != 6 or pfc is not None:
                    return None
                pfc = value[-1]
            elif oui == b"\x00\x1b\x21" and subtype == 2:
                cee = True
        pos = end

    # An ordinary LLDP frame is the control when DCBX is disabled.
    if ttl_value is None or not found_end:
        return None
    return {"ttl": ttl_value, "apps": sorted(apps), "pfc": pfc, "cee": cee}


def main():
    summaries = []
    received = 0
    deadline = time.monotonic() + WINDOW
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as sock:
        sock.bind((DEVICE, 0))
        while received < MAX_FRAMES:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            ready, _, _ = select.select([sock], [], [], min(0.5, remaining))
            if not ready:
                continue
            frame, address = sock.recvfrom(2048)
            if len(address) < 3 or address[2] == socket.PACKET_OUTGOING:
                continue
            received += 1
            summary = decode(frame)
            if summary is not None:
                summaries.append(summary)
    print(json.dumps(summaries))


if __name__ == "__main__":
    main()
