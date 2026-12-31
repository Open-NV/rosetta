"""Fixed IPv6 probes for two isolated cEOS lab endpoints. No external traffic."""

import json
import select
import socket
import struct
import sys
import time
from contextlib import ExitStack

SOURCE = "2001:db8:2::2"
TARGETS = {
    "connected": "2001:db8:1::2",
    "accepted": "2001:db8:110::7",
    "denied": "2001:db8:111::7",
}
COUNT = 8
PORT = 40217
LIMIT = 42


def marker(stage, label, index):
    return f"rosetta:{stage}:{label}:{index}".encode("ascii")


def send(stage):
    with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as sock:
        sock.bind((SOURCE, PORT))
        sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_UNICAST_HOPS, LIMIT)
        for index in range(-3, COUNT):
            for label, address in TARGETS.items():
                if (stage == "control" or index < 0) and label != "connected":
                    continue
                message = marker(stage, label, index)
                if sock.sendto(message, (address, PORT)) != len(message):
                    raise RuntimeError("short IPv6 send")
            time.sleep(0.2 if index < 0 else 0.04)


def receive(stage):
    seen = {label: set() for label in TARGETS}
    with ExitStack() as stack:
        sockets = {}
        for label, address in TARGETS.items():
            sock = stack.enter_context(socket.socket(socket.AF_INET6, socket.SOCK_DGRAM))
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_RECVHOPLIMIT, 1)
            sock.bind((address, PORT))
            sockets[sock] = label
        print("ready", flush=True)
        until = time.monotonic() + 4
        while time.monotonic() < until:
            ready = select.select(list(sockets), [], [], max(0, until - time.monotonic()))[0]
            for sock in ready:
                message, control, flags, peer = sock.recvmsg(128, socket.CMSG_SPACE(4))
                limits = [
                    struct.unpack("i", v)[0]
                    for level, kind, v in control
                    if level == socket.IPPROTO_IPV6 and kind == socket.IPV6_HOPLIMIT
                ]
                label = sockets[sock]
                if flags or peer[:2] != (SOURCE, PORT) or limits != [LIMIT - 1]:
                    raise RuntimeError("unexpected source or hop count")
                index = int(message.rsplit(b":", 1)[-1])
                if not -3 <= index < COUNT or message != marker(stage, label, index):
                    raise RuntimeError("unexpected probe")
                if index < 0 and label == "connected":
                    continue
                if index < 0:
                    raise RuntimeError("unexpected warmup")
                if index in seen[label]:
                    raise RuntimeError("duplicate probe")
                seen[label].add(index)
    return {label: len(indices) for label, indices in seen.items()}


if __name__ == "__main__":
    mode, phase = sys.argv[1:]
    if phase not in {"control", "before", "removed", "restored", "removed-again"}:
        raise SystemExit(2)
    if mode == "send":
        send(phase)
    elif mode == "receive":
        print(json.dumps(receive(phase)))
    else:
        raise SystemExit(2)
