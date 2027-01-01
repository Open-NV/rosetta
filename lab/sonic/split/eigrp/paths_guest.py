"""Measure where synthetic UDP packets arrive during the two-link EIGRP trial."""

import ctypes
import json
import os
import runpy
import socket
import struct
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path

COUNT = 24
PORTS = ("Ethernet0", "Ethernet4")
UDP = 45123
PKTINFO = getattr(socket, "IP_PKTINFO", 8)  # Linux
ADD = ("network 203.0.113.4/30", "passive-interface Ethernet4")
SCHEDULE = {
    "baseline": ((), 18),
    "passive": (ADD, 18),
    "removed-5": (tuple("no " + cmd for cmd in ADD), 5),
    "removed-18": ((), 18),
    "removed-60": ((), 60),
    "removed-120": ((), 120),
}


def require(ok):
    if not ok:
        raise ValueError("Unexpected path probe result")


def source(n, seq):
    return f"198.51.100.{(n - 1) * 32 + seq}", 46000 + seq


def add_sources(lab, side, n):
    addresses = "".join(f"address add {source(n, i)[0]}/32 dev lo\n" for i in range(1, COUNT + 1))
    subprocess.run(
        [*lab.ns[side], "ip", "-batch", "-"],
        input=addresses,
        check=True,
        text=True,
        capture_output=True,
        timeout=8,
    )


@contextmanager
def endpoint(lab, side):
    if side == "red":
        yield
        return

    def enter(fd):
        if ctypes.CDLL(None, use_errno=True).setns(fd, 0x40000000) != 0:
            raise OSError(ctypes.get_errno(), "setns")

    pid = lab.ns["blue"][2]
    original = os.open("/proc/self/ns/net", os.O_RDONLY)
    try:
        peer = os.open(f"/proc/{pid}/ns/net", os.O_RDONLY)
        try:
            enter(peer)
            try:
                yield
            finally:
                enter(original)
        finally:
            os.close(peer)
    finally:
        os.close(original)


def probe(lab, side, n, stage):
    """Measure the incoming port in the receiver's network namespace."""
    destination = f"192.0.2.{3 - n}"
    received = {port: [] for port in PORTS}
    pending = {source(n, i): i for i in range(1, COUNT + 1)}
    with ExitStack() as stack:
        with endpoint(lab, "blue" if side == "red" else "red"):
            names = {socket.if_nametoindex(port): port for port in PORTS}
            rx = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            rx.setsockopt(socket.IPPROTO_IP, PKTINFO, 1)
            rx.bind((destination, UDP))
        with endpoint(lab, side):
            for addr, seq in pending.items():
                payload = f"{stage}/{side}/{seq}".encode("ascii")
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tx:
                    tx.bind(addr)
                    require(tx.sendto(payload, (destination, UDP)) == len(payload))
        until = time.monotonic() + 1
        while pending:
            remaining = until - time.monotonic()
            if remaining <= 0:
                break
            rx.settimeout(remaining)
            try:
                data, meta, flags, addr = rx.recvmsg(128, 128)
            except socket.timeout:
                break
            seq = pending.pop(addr)
            require(not flags and data == f"{stage}/{side}/{seq}".encode("ascii"))
            ((level, kind, info),) = meta
            require(level == socket.IPPROTO_IP and kind == PKTINFO)
            index, _, address = struct.unpack("=I4s4s", info)
            require(socket.inet_ntoa(address) == destination)
            received[names[index]].append(seq)
    return {port: sorted(ids) for port, ids in received.items()}


def measure(base, pair, lab, result):
    base["preflight"]("eigrpd")
    result["phase"] = "setup"
    lab.namespace()
    lab.interfaces()
    pair["second_link"](lab)
    for side, n in base["NUMBERS"].items():
        add_sources(lab, side, n)
    lab.daemons()
    lab.load()
    start = time.monotonic()
    for name, (changes, delay) in SCHEDULE.items():
        result["phase"] = name
        if changes:
            opts = [item for command in changes for item in ("-c", command)]
            for side in base["SIDES"]:
                lab.vty(side, "-c", "configure terminal", "-c", "router eigrp 100", *opts)
            start = time.monotonic()
        time.sleep(max(0, start + delay - time.monotonic()))
        stage = result["observations"][name] = {}
        for side, n in base["NUMBERS"].items():
            sample = stage[side] = pair["read"](lab, side, n)
            elapsed = int((time.monotonic() - start) * 1000)
            arrivals = probe(lab, side, n, name)
            repeated = sample == pair["read"](lab, side, n)
            sample.update(elapsed_ms=elapsed, received_at_peer=arrivals, repeated=repeated)
        require(all(child.poll() is None for child in lab.children))
    result["phase"] = "complete"


def load(name, code):
    path = Path("/tmp") / name
    with path.open("x", encoding="ascii") as stream:
        stream.write(code)
    return runpy.run_path(str(path))


def main():
    pair = load("eigrp.py", sys.argv[1])
    base = load("interior.py", sys.argv[2])
    base["DAEMON"]["eigrp"] = "eigrpd"
    base["FAMILIES"]["eigrp"] = (4,)

    class TimedLab(base["Lab"]):
        def child(self, args):
            if args == ["unshare", "--net", "sleep", "150"]:
                args = [*args[:-1], "300"]
            return super().child(args)

    lab = TimedLab("eigrp", sys.argv[3:])
    result = {"phase": "preflight", "observations": {}}
    try:
        measure(base, pair, lab, result)
    except Exception as exc:
        result["error"] = type(exc).__name__
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        result["error_line"] = tb.tb_lineno
        result["function"] = tb.tb_frame.f_code.co_name
    finally:
        lab.close()
    print(json.dumps(result))


if __name__ == "__main__":
    main()
