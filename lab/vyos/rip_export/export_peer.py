"""Fixed RIPv2 observer bound to the private eth1 link."""

from __future__ import annotations

import os
import select
import socket
import subprocess
import sys
import time

if __package__:
    from lab.vyos.rip import rip_peer
else:
    import rip_peer

ROUTER = ("192.0.2.1", 520)
GROUP = "224.0.0.9"
PORT = 520
IFACE = "eth1"
P24 = "203.0.113.0/24"
P25 = "198.51.100.128/25"


def _verify():
    env = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}

    def inspect(args):
        result = subprocess.run(
            ["ip", *args],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
            check=False,
        )
        if result.returncode:
            raise ValueError
        return result.stdout

    if inspect(["netns", "identify"]).strip() != "rosetta-export-peer":
        raise ValueError
    names, up = set(), set()
    for line in inspect(["-o", "link", "show"]).splitlines():
        parts = line.split(":", 2)
        if len(parts) != 3:
            raise ValueError
        name = parts[1].strip().split("@", 1)[0]
        names.add(name)
        flags = parts[2].strip().split(">", 1)[0].lstrip("<").split(",")
        if "UP" in flags:
            up.add(name)
    if names != {"lo", "eth1", "eth3"} or not {"eth1", "eth3"}.issubset(up):
        raise ValueError
    addresses = {}
    for line in inspect(["-4", "-o", "addr", "show"]).splitlines():
        parts = line.split()
        if len(parts) < 4:
            raise ValueError
        addresses.setdefault(parts[1].split("@", 1)[0], []).append(parts[3])
    if addresses != {"eth1": ["192.0.2.2/30"], "eth3": ["192.0.2.14/30"]}:
        raise ValueError


def _socket():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, IFACE.encode() + b"\0")
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton("192.0.2.2"))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        sock.setsockopt(
            socket.IPPROTO_IP,
            socket.IP_ADD_MEMBERSHIP,
            socket.inet_aton(GROUP) + socket.inet_aton("192.0.2.2"),
        )
        sock.bind(("0.0.0.0", PORT))
        return sock
    except OSError:
        sock.close()
        raise


def _request(sock):
    try:
        # Full-table request, AFI zero and metric 16 (RFC 2453 section 3.9.1).
        sock.sendto(rip_peer.rip_packet(1, []) + bytes(19) + b"\x10", ROUTER)
    except OSError:
        raise ValueError from None


def _observe(sock, stage, duration):
    wanted = P24 if stage == "24" else P25
    negative = P25 if stage == "24" else P24
    updates = good = absent = poison = 0
    if stage in {"25", "withdraw"}:
        # Commit and readback take time. Keep the first withdrawal poison
        # and every response after it, even if queued during the commit.
        # The live window starts after this bounded transition queue.
        sock.setblocking(False)
        try:
            for _ in range(100):
                packet, source = sock.recvfrom(505)
                if source != ROUTER or stage == "25":
                    continue
                command, rows = rip_peer.parse_rip_packet(packet)
                if command != 2:
                    continue
                values = dict(rows)
                if len(values) != len(rows) or values.get(P24, 16) < 16:
                    raise ValueError("unexpected_router_export")
                if values.get(P25) == 16:
                    poison += 1
                    updates += 1
                    absent += 1
                elif poison and values.get(P25, 16) < 16:
                    raise ValueError("unexpected_router_export")
            raise ValueError("queue_limit")
        except BlockingIOError:
            pass
        finally:
            sock.setblocking(True)
    deadline = time.monotonic() + duration
    next_request = 0.0
    while time.monotonic() < deadline:
        now = time.monotonic()
        if now >= next_request:
            _request(sock)
            next_request = now + 2
        ready, _, _ = select.select([sock], [], [], max(0.0, min(0.5, deadline - now)))
        if not ready:
            continue
        packet, source = sock.recvfrom(505)
        if source != ROUTER:
            continue
        command, routes = rip_peer.parse_rip_packet(packet)
        if command != 2:
            continue
        updates += 1
        values = {}
        for prefix, metric in routes:
            if prefix in values:
                raise ValueError
            values[prefix] = metric
        if stage == "withdraw":
            if values.get(P24, 16) < 16:
                raise ValueError("unexpected_router_export")
            if P25 in values and values[P25] == 16:
                poison += 1
                absent += 1
            elif P25 in values and values[P25] < 16:
                good += 1
            else:
                absent += 1
        else:
            if values.get(negative, 16) < 16:
                raise ValueError("unexpected_router_export")
            if values.get(wanted, 16) < 16:
                good += 1
            if values.get(negative, 16) >= 16:
                absent += 1
    return good, absent, updates, poison


def run():
    try:
        _verify()
        sock = _socket()
    except OSError:
        print("FAIL socket_setup_failed", flush=True)
        return 1
    print("STARTED", flush=True)
    with sock:
        deadline = time.monotonic() + 300
        buffer = bytearray()
        done = set()
        while time.monotonic() < deadline:
            ready, _, _ = select.select(
                [sys.stdin], [], [], max(0.0, min(1.0, deadline - time.monotonic()))
            )
            if not ready:
                continue
            chunk = os.read(sys.stdin.fileno(), 128)
            if not chunk:
                break
            buffer.extend(chunk)
            if len(buffer) > 128:
                break
            while b"\n" in buffer:
                raw, _, rest = buffer.partition(b"\n")
                buffer[:] = rest
                if raw == b"EXIT" and done == {"24", "25", "withdraw"}:
                    print("DONE", flush=True)
                    return 0
                parts = raw.split()
                if len(parts) != 3 or parts[0] != b"OBSERVE":
                    print("FAIL unexpected_control", flush=True)
                    return 1
                stage = parts[1].decode("ascii", "ignore")
                if stage not in {"24", "25", "withdraw"} or stage in done:
                    print("FAIL unexpected_control", flush=True)
                    return 1
                try:
                    duration = int(parts[2])
                    if not 10 <= duration <= 24:
                        raise ValueError
                    good, absent, updates, poison = _observe(sock, stage, duration)
                except ValueError as exc:
                    print(
                        "FAIL unexpected_router_export"
                        if str(exc) == "unexpected_router_export"
                        else "FAIL invalid_rip_packet",
                        flush=True,
                    )
                    return 1
                except Exception:
                    print("FAIL invalid_rip_packet", flush=True)
                    return 1
                if updates > 99:
                    print("FAIL observation", flush=True)
                    return 1
                done.add(stage)
                print(f"OBS {stage} {good} {absent} {updates} {poison}", flush=True)
    print("FAIL control_timeout", flush=True)
    return 1


def main():
    try:
        return run()
    except Exception:
        print("FAIL worker_failure", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
