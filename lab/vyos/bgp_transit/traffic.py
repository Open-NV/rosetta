"""Fixed UDP measurements for a preconfigured, isolated VyOS BGP transit lab."""

from __future__ import annotations

import json
import select
import socket
import struct
import subprocess
import time

COUNT = 8
WARMUPS = 3
PORT = 40219
HOPS = 42
STAGES = frozenset({"before", "advertised", "withdrawn", "restored"})

TARGETS4 = {
    "control": "192.0.2.102",
    "allowed": "203.0.113.7",
    "denied": "203.0.113.135",
}
TARGETS6 = {
    "control": "2001:db8:1::2",
    "allowed": "2001:db8:110::7",
    "denied": "2001:db8:111::7",
}
SOURCES = {socket.AF_INET: "192.0.2.9", socket.AF_INET6: "2001:db8:2::2"}


class ProbeError(Exception):
    """A deliberately detail-free probe failure."""


def marker(stage: str, family: int, label: str, index: int) -> bytes:
    version = "4" if family == socket.AF_INET else "6"
    return f"rosetta-bgp:{stage}:v{version}:{label}:{index}".encode("ascii")


def _validate_stage(stage: str) -> None:
    if stage not in STAGES:
        raise ProbeError


def send(stage: str) -> None:
    _validate_stage(stage)
    for family, targets in ((socket.AF_INET, TARGETS4), (socket.AF_INET6, TARGETS6)):
        level, option = (
            (socket.IPPROTO_IP, socket.IP_TTL)
            if family == socket.AF_INET
            else (socket.IPPROTO_IPV6, socket.IPV6_UNICAST_HOPS)
        )
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.bind((SOURCES[family], PORT))
            sock.setsockopt(level, option, HOPS)
            for index in range(-WARMUPS, COUNT):
                for label, address in targets.items():
                    if index < 0 and label != "control":
                        continue
                    payload = marker(stage, family, label, index)
                    if sock.sendto(payload, (address, PORT)) != len(payload):
                        raise ProbeError
                time.sleep(0.12 if index < 0 else 0.035)


def _recv_hops(family: int, control: list[tuple[int, int, bytes]]) -> list[int]:
    wanted_level, wanted_type = (
        (socket.IPPROTO_IP, socket.IP_TTL)
        if family == socket.AF_INET
        else (socket.IPPROTO_IPV6, socket.IPV6_HOPLIMIT)
    )
    values = []
    for level, kind, raw in control:
        if (level, kind) == (wanted_level, wanted_type):
            if len(raw) != struct.calcsize("i"):
                raise ProbeError
            values.append(struct.unpack("i", raw)[0])
    return values


def receive(stage: str) -> dict[str, int]:
    _validate_stage(stage)
    seen = {
        (family, label): set()
        for family, targets in ((socket.AF_INET, TARGETS4), (socket.AF_INET6, TARGETS6))
        for label in targets
    }
    sockets: dict[socket.socket, tuple[int, str, str]] = {}
    opened = []
    try:
        for family, targets in ((socket.AF_INET, TARGETS4), (socket.AF_INET6, TARGETS6)):
            level, option = (
                (socket.IPPROTO_IP, getattr(socket, "IP_RECVTTL", 12))
                if family == socket.AF_INET
                else (socket.IPPROTO_IPV6, socket.IPV6_RECVHOPLIMIT)
            )
            for label, address in targets.items():
                sock = socket.socket(family, socket.SOCK_DGRAM)
                opened.append(sock)
                sock.setsockopt(level, option, 1)
                sock.bind((address, PORT))
                sockets[sock] = (family, label, SOURCES[family])
        print("READY", flush=True)
        deadline = time.monotonic() + 12
        quiet_until = deadline
        while True:
            remaining = min(deadline, quiet_until) - time.monotonic()
            if remaining <= 0:
                break
            ready = select.select(list(sockets), [], [], remaining)[0]
            if not ready:
                break
            for sock in ready:
                family, label, source = sockets[sock]
                message, ancillary, flags, peer = sock.recvmsg(256, socket.CMSG_SPACE(4))
                if (
                    flags
                    or peer[:2] != (source, PORT)
                    or _recv_hops(family, ancillary) != [HOPS - 1]
                ):
                    raise ProbeError
                try:
                    index = int(message.rsplit(b":", 1)[1])
                except (IndexError, ValueError):
                    raise ProbeError from None
                if not -WARMUPS <= index < COUNT or message != marker(stage, family, label, index):
                    raise ProbeError
                if index < 0 and label != "control":
                    raise ProbeError
                key = (family, label)
                if index in seen[key]:
                    raise ProbeError
                seen[key].add(index)
                quiet_until = time.monotonic() + 2
    finally:
        for sock in opened:
            sock.close()
    return {
        f"v{4 if family == socket.AF_INET else 6}_{label}": sum(
            i >= 0 for i in seen[(family, label)]
        )
        for family, targets in ((socket.AF_INET, TARGETS4), (socket.AF_INET6, TARGETS6))
        for label in targets
    }


def measure(stage: str) -> tuple[int, int, int, int, int, int]:
    """Run a sender and receiver in the two preconfigured namespaces."""
    _validate_stage(stage)
    receiver = subprocess.Popen(
        [
            "ip",
            "netns",
            "exec",
            "rosetta-peer",
            "python3",
            "-I",
            "/run/rosetta.py",
            "receive",
            stage,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"},
    )
    try:
        if receiver.stdout is None or not select.select([receiver.stdout], [], [], 20)[0]:
            raise ProbeError
        if receiver.stdout.readline() != b"READY\n":
            raise ProbeError
        sender = subprocess.run(
            [
                "ip",
                "netns",
                "exec",
                "rosetta-sender",
                "python3",
                "-I",
                "/run/rosetta.py",
                "send",
                stage,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=20,
            env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"},
            check=False,
        )
        if sender.returncode:
            raise ProbeError
        output, _ = receiver.communicate(timeout=20)
        result = json.loads(output.decode("ascii"))
        ordered = tuple(
            result[key]
            for key in (
                "v4_control",
                "v4_allowed",
                "v4_denied",
                "v6_control",
                "v6_allowed",
                "v6_denied",
            )
        )
        if (
            receiver.returncode
            or len(result) != 6
            or any(type(value) is not int or not 0 <= value <= COUNT for value in ordered)
        ):
            raise ProbeError
        return ordered
    except (OSError, subprocess.TimeoutExpired, UnicodeError, ValueError, KeyError, TypeError):
        raise ProbeError from None
    finally:
        if receiver.poll() is None:
            receiver.kill()
        try:
            receiver.communicate(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            pass


def worker(mode: str, stage: str) -> None:
    _validate_stage(stage)
    if mode == "send":
        send(stage)
    elif mode == "receive":
        print(json.dumps(receive(stage), sort_keys=True), flush=True)
    else:
        raise ProbeError
