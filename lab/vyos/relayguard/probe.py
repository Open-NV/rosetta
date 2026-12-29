"""Isolated forward, discard and restore checks for pre-relayed DHCPv4 traffic."""

from __future__ import annotations

import ipaddress
import os
import select
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

if __package__:
    from lab.vyos.relayprobe import probe as base
else:
    import base_probe as base

PHASES = ("forward", "discard", "restore")
EXPECTED = {"forward": (2, 3), "discard": (2, 0), "restore": (2, 3)}
SENDER = "192.0.2.2"
GIADDR = ipaddress.IPv4Address(SENDER).packed
# Circuit ID suboption 1, a single opaque octet.
RAI = b"\x01\x01A"
SERVER_ADDRESS = (base.SERVER_IP, 67)
RELAY_ADDRESS = (base.RELAY_IP, 67)
GUEST = "/run/rosetta.py"


class GuardError(Exception):
    pass


def transaction(phase, index):
    return base.XID + PHASES.index(phase) * 16 + index


def request(phase, index):
    """Both controls use a real non-local relay address. Only the middle three carry RAI."""
    raw = bytearray(base.packet(1)[:243])
    raw[3] = 1
    raw[24:28] = GIADDR
    struct.pack_into("!I", raw, 4, transaction(phase, index))
    if index in (1, 2, 3):
        raw.extend(bytes((82, len(RAI))) + RAI)
    raw.append(255)
    return bytes(raw).ljust(300, b"\0")


def check_request(raw, peer, phase):
    try:
        opts = base.parse_options(raw)
        xid = struct.unpack_from("!I", raw, 4)[0]
        index = xid - transaction(phase, 0)
        if (
            peer[1] != 67
            or index not in range(5)
            or raw[:4] != b"\x01\x01\x06\x02"
            or raw[24:28] != GIADDR
            or raw[28:34] != base.CLIENT_MAC
            or opts.get(53) != b"\x01"
            or (index in (1, 2, 3) and opts.get(82) != RAI)
        ):
            raise ValueError
        return index
    except (ValueError, struct.error):
        raise GuardError("observation") from None


def send_requests(phase):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        sender.bind((SENDER, 67))
        for index in range(5):
            raw = request(phase, index)
            if sender.sendto(raw, RELAY_ADDRESS) != len(raw):
                raise GuardError("client")
            time.sleep(0.20)
    print("sent 5", flush=True)


def observe(phase):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        receiver.bind(SERVER_ADDRESS)
        print("ready", flush=True)
        deadline = time.monotonic() + 7
        seen = []
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            receiver.settimeout(remaining)
            try:
                raw, peer = receiver.recvfrom(1500)
            except socket.timeout:
                break
            index = check_request(raw, peer, phase)
            if seen and index <= seen[-1]:
                raise GuardError("observation")
            seen.append(index)
    controls = sum(i in (0, 4) for i in seen)
    print(controls, len(seen) - controls, flush=True)


def worker(role, phase):
    namespace = {"client": base.CLIENT_NS, "server": base.SERVER_NS}.get(role)
    if (
        not namespace
        or phase not in PHASES
        or os.geteuid() != 0
        or sys.argv[0] != GUEST
        or not os.path.samefile("/proc/self/ns/net", Path("/run/netns") / namespace)
    ):
        return 2
    if role == "server":
        observe(phase)
    else:
        send_requests(phase)
    return 0


def command(role, phase):
    ns = base.SERVER_NS if role == "server" else base.CLIENT_NS
    return ["ip", "netns", "exec", ns, sys.executable, "-I", GUEST, role, phase]


def compare(phase):
    child = subprocess.Popen(
        command("server", phase), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=base._env()
    )
    try:
        if not select.select([child.stdout], [], [], 6)[0] or child.stdout.readline() != b"ready\n":
            raise GuardError("server")
        sent = subprocess.run(
            command("client", phase), capture_output=True, env=base._env(), timeout=6, check=False
        )
        if sent.returncode or sent.stdout != b"sent 5\n":
            raise GuardError("client")
        data = child.communicate(timeout=10)[0]
        if child.returncode or data not in {
            f"{a} {b}\n".encode() for a in range(3) for b in range(4)
        }:
            raise GuardError("server")
        return tuple(map(int, data.split()))
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=3)
        child.stdout.close()


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    failure = None
    try:
        initial = base.verify_preflight()
        for index, phase in enumerate(PHASES):
            policy = "forward" if phase == "restore" else phase
            masks = base.configure(initial, policy, change_only=index > 0)
            print("ROSETTA_GUARD readback", phase, masks, flush=True)
            if index == 0:
                base.endpoint(base.SERVER_NS, base.SERVER_IF, created, base.SERVER_IP)
                base.endpoint(base.CLIENT_NS, base.CLIENT_IF, created, SENDER)
            time.sleep(3)
            counts = compare(phase)
            print("ROSETTA_GUARD observed", phase, *counts, flush=True)
            if counts != EXPECTED[phase]:
                raise GuardError("observation")
    except base.Failed as exc:
        failure = exc.reason
    except GuardError as exc:
        failure = str(exc)
    except Exception:
        failure = "internal"
    finally:
        if not base.cleanup(created):
            failure = "cleanup"
    if failure:
        print("ROSETTA_GUARD fail", failure, flush=True)
        return 1
    print("ROSETTA_GUARD cleanup", flush=True)
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3:
        sys.exit(worker(*sys.argv[1:]))
    sys.exit(main())
