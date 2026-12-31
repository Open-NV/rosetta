"""Count fixed synthetic traffic on the six private cEOS veth pairs."""

import json
import os
import select
import socket
import struct
import time
from contextlib import ExitStack
from pathlib import Path

PORTS = tuple(range(2, 8))
TAGS = (0, 220, 221, 222, 223, 224)  # Zero in this test plan means no tag.
CASES = tuple((p, tag) for p in PORTS for tag in ((0,) if p < 6 else TAGS))
COUNT = 4
SOL_PACKET, PACKET_AUXDATA = 263, 8
VLAN_VALID, TPID_VALID = 1 << 4, 1 << 6
TYPE = bytes.fromhex("88b5")
TAG = bytes.fromhex("8100")


def tag_bytes(tag):
    return TAG + struct.pack("!H", tag) if tag else b""


def restore(frame, ancillary):
    """Put a kernel-stripped VLAN back before checking the complete frame."""
    for level, kind, data in ancillary:
        if (level, kind) == (SOL_PACKET, PACKET_AUXDATA):
            status, _, _, _, _, tci, tpid = struct.unpack_from("=IIIHHHH", data)
            if status & VLAN_VALID:
                header = struct.pack("!HH", tpid if status & TPID_VALID else 0x8100, tci)
                return frame[:12] + header + frame[12:]
    return frame


def check_peer(port):
    if not Path("/.dockerenv").is_file() or any(
        os.environ.get(key) != "1" for key in ("ROSETTA_EOS_SWITCH", "ROSETTA_EOS_QUIET_PEERS")
    ):
        raise RuntimeError("isolated switch lab required")
    root = Path("/sys/class/net")
    peer = root / f"labsw{port}"
    other = root / f"eth{port}"
    for a, b in [(peer, other), (other, peer)]:
        if (a / "ifindex").read_text() != (b / "iflink").read_text():
            raise RuntimeError("private link mismatch")
    return peer.name


def measure():
    marker = b"ROSETTA-VLAN-" + os.urandom(16)
    sent = {}
    rows = []
    observed = set()
    anomalies = 0
    with ExitStack() as stack:
        links = {}
        for port in PORTS:
            name = check_peer(port)
            link = stack.enter_context(
                socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
            )
            link.setsockopt(SOL_PACKET, PACKET_AUXDATA, 1)
            link.bind((name, 0))
            links[port] = link
        receivers = {link: str(n) for n, link in links.items()}
        for i, (port, tag) in enumerate(CASES):
            # A fixed source per ingress port prevents MAC movement between ports.
            macs = b"\xff" * 6 + bytes((2, 0, 0, 0, 0x55, port))
            rows.append({"port": port, "tag": tag, "sent": COUNT, "received": {}})
            for n in range(COUNT):
                payload = TYPE + marker + bytes((i, n)) + bytes(32)
                frame = macs + tag_bytes(tag) + payload
                for out_tag in TAGS:
                    sent[macs + tag_bytes(out_tag) + payload] = (i, n, out_tag)
                if links[port].send(frame) != len(frame):
                    raise RuntimeError("short frame send")
                time.sleep(0.012)

        until = time.monotonic() + 2.5
        while time.monotonic() < until:
            ready, _, _ = select.select(list(receivers), [], [], max(0, until - time.monotonic()))
            if not ready:
                break
            for rx in ready:
                data, aux, flags, address = rx.recvmsg(512, 128)
                if address[2] == socket.PACKET_OUTGOING or marker not in data:
                    continue
                match = sent.get(restore(data, aux))
                if flags or match is None:
                    anomalies += 1
                    continue
                i, n, tag = match
                port = receivers[rx]
                identity = (i, n, port)
                if identity in observed:
                    anomalies += 1
                    continue
                observed.add(identity)
                tags = rows[i]["received"].setdefault(port, {})
                tags[str(tag)] = tags.get(str(tag), 0) + 1
    return {"cases": rows, "anomalies": anomalies}


if __name__ == "__main__":
    print(json.dumps(measure()))
