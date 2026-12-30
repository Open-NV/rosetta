#!/usr/bin/env python3
"""Bounded RIPv2 observer for the fixed static redistribution trial."""

from __future__ import annotations

import select
import sys
import time

if "rip" not in globals():
    from lab.eos.rip import peer_worker as rip

PREFIXES = ("203.0.113.0/24", "198.51.100.128/25")
MAX_WINDOW = 85


def event(name: str) -> None:
    print("EVENT " + name, flush=True)


def window(sock, label: str, seconds: int) -> tuple[str, list[str], int]:
    if label not in {"shutdown", "active", "withdrawn"} or not 1 <= seconds <= MAX_WINDOW:
        raise ValueError("invalid_window")
    deadline = time.monotonic() + seconds
    live_seen: set[str] = set()
    poison_seen: set[str] = set()
    update_count = 0
    while time.monotonic() < deadline:
        ready, _, _ = select.select([sock], [], [], max(0.0, min(1.0, deadline - time.monotonic())))
        if sock not in ready:
            continue
        data, source = sock.recvfrom(rip.MAX_PACKET + 1)
        if source != (rip.EOS_IP, rip.RIP_PORT):
            continue
        command, rows = rip.parse_rip_packet(data)
        if command != 2:
            continue
        update_count += 1
        if len({prefix for prefix, _ in rows}) != len(rows):
            raise ValueError("duplicate_prefix")
        metrics = {prefix: metric for prefix, metric in rows if prefix in PREFIXES}
        if any(prefix not in PREFIXES and metric < 16 for prefix, metric in rows):
            raise ValueError("unexpected_live_prefix")
        for prefix, metric in metrics.items():
            (live_seen if metric < 16 else poison_seen).add(prefix)
    mask = "".join("1" if prefix in live_seen else "0" for prefix in PREFIXES)
    poisons = [prefix for prefix in PREFIXES if prefix in poison_seen]
    return mask, poisons, update_count


def run() -> int:
    rip.verify_namespace_interface()
    with rip.open_rip_socket() as sock:
        event("peer_listener_ready")
        for label, seconds in (("shutdown", 35), ("active", 75), ("withdrawn", 35)):
            command = sys.stdin.readline().strip()
            if command == "EXIT":
                event("completed")
                return 0
            if command != f"WINDOW {label} {seconds}":
                raise ValueError("unexpected_control")
            mask, poisons, update_count = window(sock, label, seconds)
            print(
                "RESULT %s %s %s %s" % (label, mask, ",".join(poisons) or "none", update_count),
                flush=True,
            )
        event("completed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(run())
    except Exception as exc:
        print(
            "ERROR "
            + (
                str(exc)
                if str(exc)
                in {
                    "unexpected_control",
                    "unexpected_live_prefix",
                    "invalid_window",
                    "peer_namespace_mismatch",
                    "interface_state_mismatch",
                    "address_mismatch",
                    "socket_setup_failed",
                    "ip_inspection_failed",
                }
                else "worker_failure"
            ),
            flush=True,
        )
        raise SystemExit(1)
