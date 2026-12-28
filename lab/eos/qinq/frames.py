"""Closed two-veth test. Only the fixed, laboratory-only EtherType and payload are measured."""

import json
import os
from pathlib import Path
import socket
import struct
import time

PORTS = ("labaccess2", "labaccess3")
SOL_PACKET, PACKET_AUXDATA = 263, 8
TAG, TYPE = 0x8100, 0x88B5
CASES = (
    ("access-untagged", 0, (), (301,)),
    ("push-110", 0, (110,), (301, 110)),
    ("push-210", 0, (210,), (301, 210)),
    ("pop-110", 1, (301, 110), (110,)),
    ("wrong-outer", 1, (302, 110), None),
    ("pop-210", 1, (301, 210), (210,)),
    ("return-untagged", 1, (301,), ()),
)


def encode(tags):
    return b"".join(struct.pack("!HH", TAG, vlan) for vlan in tags)


def restore(data, ancillary):
    for kind, key, value in ancillary:
        if (kind, key) == (SOL_PACKET, PACKET_AUXDATA):
            status, _, _, _, _, tci, tpid = struct.unpack_from("=IIIHHHH", value)
            if status & (1 << 4):  # TP_STATUS_VLAN_VALID
                ethertype = tpid if status & (1 << 6) else TAG
                return data[:12] + struct.pack("!HH", ethertype, tci) + data[12:]
    return data


def ethernet(name):
    return bytes.fromhex(
        (Path("/sys/class/net") / name / "address").read_text().strip().replace(":", "")
    )


def run():
    if os.environ.get("ROSETTA_EOS_ACCESS") != "1":
        raise RuntimeError("missing isolated test endpoints")
    ports = []
    for ordinal, name in enumerate(PORTS, 2):
        physical = Path("/sys/class/net") / f"eth{ordinal}"
        if (physical / "ifindex").read_text() != (
            Path("/sys/class/net") / name / "iflink"
        ).read_text():
            raise RuntimeError("endpoint is not paired with the intended guest port")
        link = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
        link.bind((name, 0))
        link.setsockopt(SOL_PACKET, PACKET_AUXDATA, 1)
        ports.append(link)
    addrs = [ethernet(name) for name in PORTS]
    marker = b"ROSETTA-QINQ-" + os.urandom(16)
    rows = []
    for i, (label, src, initial, expected) in enumerate(CASES):
        macs = addrs[1 - src] + addrs[src]
        receiver = ports[1 - src]
        payloads = [struct.pack("!H", TYPE) + marker + bytes([i, n]) + b"." * 32 for n in range(3)]
        received = set()
        anomalies = 0
        for payload in payloads:
            frame = macs + encode(initial) + payload
            if ports[src].send(frame) != len(frame):
                raise RuntimeError("short transmission")
            time.sleep(0.03)
        deadline = time.monotonic() + 1.4
        while time.monotonic() < deadline:
            receiver.settimeout(max(0.001, deadline - time.monotonic()))
            try:
                data, ancillary, flags, source = receiver.recvmsg(512, 128)
            except socket.timeout:
                break
            if source[2] == socket.PACKET_OUTGOING or marker not in data:
                continue
            data = restore(data, ancillary)
            matches = [
                n
                for n, payload in enumerate(payloads)
                if expected is not None and data == macs + encode(expected) + payload
            ]
            if flags or len(matches) != 1 or matches[0] in received:
                anomalies += 1
            else:
                received.add(matches[0])
        rows.append(
            dict(case=label, sent=len(payloads), matched=len(received), unexpected=anomalies)
        )
    return rows


if __name__ == "__main__":
    print(json.dumps(run()))
