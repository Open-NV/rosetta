"""Ethernet peer inside the disposable VyOS guest's isolated namespace."""

from __future__ import annotations

import json
import os
import socket
import sys
from contextlib import ExitStack
from pathlib import Path

from lab.c8000v.bfd_path import Relay

NAMESPACE = "rosetta-bfd"
PORTS = ("eth2", "eth3")
FAILURES = {
    "socket-error",
    "wrong-guest",
    "wrong-peer-links",
    "arp-timeout",
    "control-envelope",
    "control-payload",
    "unexpected-control-state",
    "session-mismatch",
    "gateway-changed",
    "control-port",
    "echo-sender",
    "unexpected-return",
    "unexpected-egress",
    "unexpected-next-hop",
    "local-expiry",
    "incomplete-path-series",
    "inconsistent-path-counts",
    "inconsistent-return-counts",
    "lost-connected-control",
    "missing-primary-path",
    "missing-backup-or-withdrawal",
    "missing-router-down",
}


def private_links():
    if (
        os.geteuid() != 0
        or Path(sys.argv[0]).resolve() != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or os.stat("/proc/self/ns/net").st_ino != os.stat("/run/netns/" + NAMESPACE).st_ino
        or os.stat("/proc/self/ns/net").st_ino == os.stat("/proc/1/ns/net").st_ino
    ):
        raise ValueError("wrong-guest")
    root = Path("/sys/class/net")
    if {name for _, name in socket.if_nameindex() if name.startswith("eth")} != set(PORTS):
        raise ValueError("wrong-peer-links")
    for i, name in enumerate(PORTS):
        if (root / name / "address").read_text().strip() != f"52:54:00:12:34:{58 + i}":
            raise ValueError("wrong-peer-links")


class HubRelay(Relay):
    def open_links(self, stack):
        private_links()
        self.links = {}
        for number, name in enumerate(PORTS):
            link = stack.enter_context(socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0))
            link.setsockopt(263, 23, 1)  # SOL_PACKET, PACKET_IGNORE_OUTGOING
            link.bind((name, 3))  # ETH_P_ALL only on the two guest peers
            self.links[link] = number
        self.senders = list(self.links)
        self.routers = [None, None]
        self.pending = {}
        self.series = {}

    def stage(self, name):
        print("phase " + name, flush=True)

    def save_progress(self, report):
        self.series = report


def measure():
    status = "passed"
    relay = None
    try:
        with ExitStack() as stack:
            relay = HubRelay(stack)
            relay.run()
    except ValueError as exc:
        if str(exc) not in FAILURES:
            raise
        status = str(exc)
    except OSError:
        status = "socket-error"
    print(json.dumps({"status": status, "series": relay.series if relay else {}}), flush=True)
    return 0
