"""Fixed, isolated IPv4 SONiC VS to FRR RIP interoperability guest."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import partner


def require(condition):
    if not condition:
        raise ValueError("Unexpected lab state")


def main():
    children = []
    step = "isolation"
    try:
        require(len(sys.argv) == 2)
        candidate = sys.argv[1]
        candidate.encode("ascii")
        partner.preflight()

        step = "ethernet"
        for number in ("0", "4"):
            port = "Ethernet" + number
            peer = "peer" + number
            partner.ip("link", "add", port, "type", "veth", "peer", "name", peer)
            for name in (port, peer):
                partner.ip("link", "set", name, "addrgenmode", "none")
            partner.ip(
                "addr", "add", "192.0.2.102/30" if number == "0" else "203.0.113.1/25", "dev", port
            )
            partner.ip("link", "set", port, "up")
            partner.ip("link", "set", peer, "up")
        partner.ip("addr", "add", "203.0.113.129/25", "dev", "Ethernet4")

        step = "daemons"
        partner.start_daemons(children)

        step = "load"
        with Path("/tmp/extranet.cfg").open("x", encoding="ascii") as stream:
            stream.write(candidate)
        partner.run("vtysh", "-f", "/tmp/extranet.cfg")
        time.sleep(2)

        step = "readback"
        captured = partner.project(partner.run("vtysh", "-c", "show running-config"), candidate)
        with Path("/tmp/ready").open("x", encoding="ascii") as stream:
            stream.write(captured)

        step = "wait"
        deadline = time.monotonic() + 360
        while not Path("/tmp/stop").exists() and time.monotonic() < deadline:
            time.sleep(0.25)

        step = "final_readback"
        require(
            captured
            == partner.project(partner.run("vtysh", "-c", "show running-config"), candidate)
        )
        return {"phase": "complete"}
    except Exception:
        return {"phase": step}
    finally:
        for child in reversed(children):
            if child.poll() is None:
                try:
                    child.terminate()
                    child.wait(timeout=1)
                except (OSError, subprocess.TimeoutExpired):
                    pass


if __name__ == "__main__":
    print(json.dumps(main()))
