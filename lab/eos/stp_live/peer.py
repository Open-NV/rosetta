"""One Linux STP bridge on a private port and a VLAN delivery control."""

import json
import os
import select
import socket
import subprocess
import time
from pathlib import Path

BRIDGE = "roststp"
LINK = "labsw2"
NET = Path("/sys/class/net")


def private_ports():
    if os.environ.get("ROSETTA_EOS_SWITCH") != "1" or not Path("/.dockerenv").exists():
        raise RuntimeError("Expected the isolated switching guest")
    for number in (2, 3, 4, 6):
        port = NET / ("eth%d" % number)
        peer = NET / ("labsw%d" % number)
        for source, target in ((port, peer), (peer, port)):
            if (source / "ifindex").read_text() != (target / "iflink").read_text():
                raise RuntimeError("Private Ethernet pair required")
        if (peer / "master").exists() and (
            number != 2 or (peer / "master").resolve() != (NET / BRIDGE).resolve()
        ):
            raise RuntimeError("Unexpected peer attachment")
    if (NET / BRIDGE).exists():
        members = list((NET / BRIDGE / "brif").iterdir())
        if [member.name for member in members] != [LINK]:
            raise RuntimeError("Bridge must have only one private member")


def ip(*args):
    subprocess.run(["ip", "link", *args], check=True, timeout=4)


def attach():
    private_ports()
    if (NET / BRIDGE).exists():
        raise RuntimeError("Bridge already exists")
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as observer:
        observer.bind((LINK, 0))
        ip("add", "name", BRIDGE, "type", "bridge", "priority", "0", "stp_state", "1")
        ip("set", LINK, "master", BRIDGE)
        private_ports()
        ip("set", BRIDGE, "up")
        end = time.monotonic() + 5
        sent = 0
        while time.monotonic() < end:
            if not select.select([observer], [], [], max(0, end - time.monotonic()))[0]:
                break
            frame, addr = observer.recvfrom(256)
            if (
                addr[2] == socket.PACKET_OUTGOING
                and frame[:6] == bytes.fromhex("0180c2000000")
                and frame[14:21] == bytes.fromhex("42420300000000")
            ):
                sent += 1
        return sent


def detach():
    private_ports()
    ip("set", BRIDGE, "down")
    ip("set", LINK, "nomaster")
    ip("del", BRIDGE, "type", "bridge")
    return not (NET / BRIDGE).exists() and not (NET / LINK / "master").exists()


def delivery():
    private_ports()
    sockets = {}
    try:
        for name in ("labsw2", "labsw3", "labsw4", "labsw6"):
            sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
            sockets[name] = sock
            sock.bind((name, 0))
        marker = b"ROSETTA-STP" + os.urandom(16)
        packets = [
            bytes.fromhex("ffffffffffff02000000005388b5") + marker + bytes([n]) + bytes(24)
            for n in range(4)
        ]
        received = {sockets[name]: set() for name in ("labsw2", "labsw4", "labsw6")}
        for frame in packets:
            if sockets["labsw3"].send(frame) != len(frame):
                raise RuntimeError("Short frame write")
            time.sleep(0.04)
        end = time.monotonic() + 1
        while time.monotonic() < end:
            for sock in select.select(list(received), [], [], max(0, end - time.monotonic()))[0]:
                frame, addr = sock.recvfrom(256)
                if addr[2] == socket.PACKET_OUTGOING or marker not in frame:
                    continue
                if frame not in packets or frame in received[sock]:
                    raise RuntimeError("Unexpected lab frame")
                received[sock].add(frame)
        return [len(hits) for hits in received.values()]
    finally:
        for sock in sockets.values():
            sock.close()


def measure(action):
    return {"on": attach, "off": detach, "test": delivery}[action]()


if __name__ == "__main__":
    import sys

    print(json.dumps(measure(sys.argv[1])))
