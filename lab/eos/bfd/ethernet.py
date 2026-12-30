"""Private veth transport for the fixed two-link BFD experiment."""

import json
import os
import socket
from contextlib import ExitStack
from pathlib import Path

from .bfd_path import Relay


def check_pair(number):
    root = Path("/sys/class/net")
    physical = root / ("eth%d" % number)
    peer = root / ("labaccess%d" % number)
    if (physical / "ifindex").read_text() != (peer / "iflink").read_text() or (
        physical / "iflink"
    ).read_text() != (peer / "ifindex").read_text():
        raise ValueError("wrong-private-link")
    return peer.name


class EthernetRelay(Relay):
    def open_links(self, stack):
        if os.environ.get("ROSETTA_EOS_ACCESS") != "1" or not Path("/.dockerenv").is_file():
            raise ValueError("wrong-guest")
        peers = [check_pair(n) for n in (2, 3)]
        self.links = {}
        for port, name in enumerate(peers):
            link = stack.enter_context(socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0))
            # Linux SOL_PACKET / PACKET_IGNORE_OUTGOING. Start reception only on bind.
            link.setsockopt(263, 23, 1)
            link.bind((name, 3))
            self.links[link] = port
        self.senders = list(self.links)
        self.routers = [None, None]
        self.pending = {}
        self.series = {}

    def gateway_pair_allowed(self):
        # cEOS may use the same router MAC on both routed interfaces.
        return True

    def stage(self, name):
        print("phase " + name, flush=True)

    def save_progress(self, report):
        self.series = report


def measure():
    result = {"status": "passed", "series": {}}
    with ExitStack() as stack:
        try:
            relay = EthernetRelay(stack)
            result["series"] = relay.series
            try:
                relay.run()
            finally:
                result["series"] = relay.series
        except ValueError as exc:
            result["status"] = str(exc)
        except OSError:
            result["status"] = "socket-error"
    print(json.dumps(result), flush=True)
