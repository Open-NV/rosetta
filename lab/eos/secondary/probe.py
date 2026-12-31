"""Check explicit address roles and connected networks on two isolated cEOS links."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from ipaddress import ip_interface
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container

ADDRESSES = {
    "Ethernet2.17": ("203.0.113.161/27", "192.0.2.33/27", "198.51.100.65/27"),
    "Ethernet3": ("198.51.100.193/27", "203.0.113.33/27", "192.0.2.161/27"),
}
# The relative position in each tuple identifies the primary before rendering.
STAGES = {
    "primary": (0,),
    "two-secondary": (0, 2, 1),
    "one-removed": (0, 1),
    "swapped": (1, 0, 2),
    "restored": (0, 2, 1),
    "cleared": (),
}
PARENT = ("interface Ethernet2", "no switchport", "no shutdown", "exit")
SETUP = (
    "ip routing",
    *PARENT,
    "interface Ethernet2.17",
    "encapsulation dot1q vlan 410",
    "no shutdown",
    "exit",
    "interface Ethernet3",
    "no switchport",
    "no shutdown",
    "exit",
)


def commands(before, after):
    """Remove secondaries before replacing the primary. Keep unaffected roles unchanged."""
    for port, addresses in ADDRESSES.items():
        yield "interface " + port
        for index in reversed(before):
            if index not in after or before[:1] != after[:1]:
                yield (
                    "no ip address "
                    + addresses[index]
                    + (" secondary" if index != before[0] else "")
                )
        for index in after:
            if index not in before or before[:1] != after[:1]:
                yield "ip address " + addresses[index] + (" secondary" if index != after[0] else "")
        yield "exit"


def project(raw):
    """Reject unexpected address lines. Only emit the pinned interface and IP literals."""
    ports = {port: [] for port in ADDRESSES}
    port = None
    for line in raw.splitlines():
        if not line.startswith(" "):
            port = line.removeprefix("interface ") if line.startswith("interface ") else None
        elif port in ports and line.strip().startswith("ip address "):
            command = line.strip()
            if command not in {
                "ip address " + addr + suffix
                for addr in ADDRESSES[port]
                for suffix in ("", " secondary")
            }:
                raise CampaignError("unexpected address in readback")
            ports[port].append(command)
    return ports


def connected(cid):
    reply = subprocess.run(
        ["docker", "exec", cid, "Cli", "-p", "15", "-c", "show ip route | json"],
        capture_output=True,
        timeout=12,
        check=True,
    )
    table = json.loads(reply.stdout)["vrfs"]["default"]["routes"]
    result = {}
    for port, addresses in ADDRESSES.items():
        for address in addresses:
            prefix = str(ip_interface(address).network)
            route = table.get(prefix)
            if route is None:
                continue
            if route.get("routeType", "").lower() != "connected" or [
                via.get("interface") for via in route["vias"]
            ] != [port]:
                raise CampaignError("unexpected path for test network")
            result[prefix] = port
    return result


def expected(indices):
    return {
        str(ip_interface(addresses[i]).network): port
        for port, addresses in ADDRESSES.items()
        for i in indices
    }


def run(cid, output):
    if not re.fullmatch("[a-f0-9]{64}", cid) or output.exists():
        raise ValueError("expected immutable guest ID and fresh report")
    verify_owned_container(cid)
    report = {"started": datetime.now(timezone.utc).isoformat(), "stages": [], "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        cli.command("terminal length 0", "exec")
        if any(project(cli.command("show running-config", "exec")).values()) or connected(cid):
            raise CampaignError("expected clean links")
        previous = ()
        for stage, required in STAGES.items():
            plan = list(commands(previous, required))
            if stage == "primary":
                plan[:0] = SETUP
            entry = {"stage": stage, "accepted": []}
            report["stages"].append(entry)
            cli.command("configure", "global")
            for cmd in plan:
                mode = "global" if cmd in ("exit", "ip routing") else "interface"
                cli.command(cmd, mode, retries=5, retry_delay=3)
                entry["accepted"].append(cmd)
            cli.command("end", "exec")
            entry["readback"] = project(cli.command("show running-config", "exec"))
            for _ in range(12):
                entry["connected"] = connected(cid)
                if entry["connected"] == expected(required):
                    break
                time.sleep(1)
            time.sleep(1)
            entry["repeat"] = project(cli.command("show running-config", "exec"))
            entry["connected_repeat"] = connected(cid)
            previous = required
        report["complete"] = True
    finally:
        cli.close()
        report["finished"] = datetime.now(timezone.utc).isoformat()
        output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
