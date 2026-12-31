"""Measure fixed Ethernet unicast destinations inside the isolated cEOS guest."""

import json
import os
import select
import socket
import time
from contextlib import ExitStack

if __package__:
    from lab.eos.vlan_path import frames
else:
    import frames  # Included in the guest archive alongside this script.

ACCESS = bytes.fromhex("02000051aa01")
UPLINK = bytes.fromhex("02000051bb02")
UNKNOWN = bytes.fromhex("02000051cc03")
ROWS = (
    *(("unknown", 6, tag) for tag in frames.TAGS),
    *(("learned", 6, tag) for tag in frames.TAGS),
    *(("return", port, 0) for port in range(2, 6)),
)


def prime(links):
    """Announce the same source separately on each VLAN, then seed the return path."""
    for port in range(2, 6):
        vlan = 218 + port
        for ingress, source, tag in [(port, ACCESS, 0), (7, UPLINK, 0 if vlan == 220 else vlan)]:
            data = (
                b"\xff" * 6
                + source
                + frames.tag_bytes(tag)
                + frames.TYPE
                + b"ROSETTA-LEARN"
                + bytes(48)
            )
            for _ in range(2):
                if links[ingress].send(data) != len(data):
                    raise RuntimeError("short learning frame")
                time.sleep(0.025)
    time.sleep(1.5)


def run():
    marker = b"ROSETTA-UNICAST-" + os.urandom(16)
    with ExitStack() as stack:
        sockets = {}
        for p in frames.PORTS:
            peer = frames.check_peer(p)
            link = stack.enter_context(
                socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
            )
            link.setsockopt(frames.SOL_PACKET, frames.PACKET_AUXDATA, 1)
            link.bind((peer, 0))
            sockets[p] = link
        prime(sockets)
        receivers = {rx: str(p) for p, rx in sockets.items()}
        records = []
        sent = {}
        seen = set()
        anomalies = 0
        for index, (kind, ingress, tag) in enumerate(ROWS):
            if index in (6, 12):
                time.sleep(1)
            src = ACCESS if kind == "return" else UPLINK
            dst = {"unknown": UNKNOWN, "learned": ACCESS, "return": UPLINK}[kind]
            records.append({"kind": kind, "ingress": ingress, "tag": tag, "received": {}})
            for seq in range(frames.COUNT):
                body = frames.TYPE + marker + bytes((index, seq)) + bytes(30)
                for egress in frames.TAGS:
                    sent[dst + src + frames.tag_bytes(egress) + body] = (index, seq, egress)
                data = dst + src + frames.tag_bytes(tag) + body
                if sockets[ingress].send(data) != len(data):
                    raise RuntimeError("short unicast send")
                time.sleep(0.02)
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            ready, _, _ = select.select(
                list(receivers), [], [], max(0, deadline - time.monotonic())
            )
            if not ready:
                break
            for rx in ready:
                data, aux, flags, addr = rx.recvmsg(512, 128)
                if addr[2] == socket.PACKET_OUTGOING or marker not in data:
                    continue
                match = sent.get(frames.restore(data, aux))
                if flags or match is None:
                    anomalies += 1
                    continue
                i, seq, out = match
                port = receivers[rx]
                key = (i, seq, port)
                if key in seen:
                    anomalies += 1
                    continue
                seen.add(key)
                counts = records[i]["received"].setdefault(port, {})
                counts[str(out)] = counts.get(str(out), 0) + 1
        return {"sent_per_case": frames.COUNT, "anomalies": anomalies, "cases": records}


if __name__ == "__main__":
    print(json.dumps(run()))
