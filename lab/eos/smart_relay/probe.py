"""Observe DHCPv4 relay choices on two private cEOS ports, without offering leases."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container

CLIENT = "interface Ethernet2"
UPSTREAM = "interface Ethernet3"
SUBNETS = "ip dhcp relay all-subnets"
DEFAULT = SUBNETS + " default"
IPS = {
    CLIENT: (
        "ip address 192.0.2.1/24",
        "ip address 198.51.100.1/24 secondary",
        "ip helper-address 203.0.113.2",
    ),
    UPSTREAM: ("ip address 203.0.113.1/30",),
}
PLAN = {
    "baseline": (
        "ip routing",
        CLIENT,
        "no switchport",
        *IPS[CLIENT],
        "no shutdown",
        "exit",
        UPSTREAM,
        "no switchport",
        *IPS[UPSTREAM],
        "no shutdown",
        "exit",
    ),
    "global": (DEFAULT,),
    "port-off": (CLIENT, "no " + SUBNETS, "exit"),
    "inherit": (CLIENT, "default " + SUBNETS, "exit"),
    "port-on": ("no " + DEFAULT, CLIENT, SUBNETS, "exit"),
    "reset": (CLIENT, "default " + SUBNETS, "exit"),
}


def select_config(raw):
    """Retain only literal lab commands in their original contexts."""
    selected = []
    port = None
    for line in raw.splitlines():
        cmd = line.strip()
        if not line.startswith(" "):
            port = cmd if cmd in IPS else None
            if port or cmd in ("ip routing", DEFAULT, "no " + DEFAULT):
                selected.append(cmd)
            elif cmd.startswith(("ip dhcp relay all-subnets", "no ip dhcp relay all-subnets")):
                raise CampaignError("unexpected global relay setting")
        elif port and cmd.startswith(
            ("ip address ", "ip helper-address ", SUBNETS, "no " + SUBNETS)
        ):
            if cmd not in IPS[port] and not (port == CLIENT and cmd in (SUBNETS, "no " + SUBNETS)):
                raise CampaignError("unexpected interface setting")
            selected.append(" " + cmd)
    return selected


def status(raw):
    """Record only explicit global and client-port status if this release reports them."""
    state = {}
    scope = "global"
    for line in raw.splitlines():
        text = line.strip()
        if text.startswith("Interface:"):
            scope = "client" if text.split(":", 1)[1].strip() == "Ethernet2" else None
        match = re.fullmatch(r"(?:DHCP )?Smart Relay(?: is|:)?\s+(enabled|disabled)\.?", text, re.I)
        if scope and match:
            if scope in state:
                raise CampaignError("duplicate smart relay status")
            state[scope] = match[1].lower()
    return state


def measure(cid, stage):
    verify_owned_container(cid)
    worker = Path(__file__).with_name("worker.py")
    result = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-", str(stage)],
        input=worker.read_bytes(),
        timeout=27,
        capture_output=True,
    )
    if result.returncode or len(result.stdout) > 4096:
        failure = re.fullmatch(
            rb'\{"error": "(io|worker)", "line": ([0-9]{1,3})\}', result.stdout.strip()
        )
        if failure:
            raise CampaignError(f"DHCP observer {failure[1].decode()} at line {int(failure[2])}")
        raise CampaignError("isolated DHCP observer failed")
    return validate(json.loads(result.stdout))


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"sends", "gateways", "resolved"}
        or type(data["resolved"]) is not bool
        or not isinstance(data["sends"], list)
        or len(data["sends"]) != 7
    ):
        raise CampaignError("incomplete DHCP observation")
    counts = Counter()
    for row in data["sends"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"sent", "forwarded"}
            or type(row["sent"]) is not int
            or row["sent"] != 1
            or not isinstance(row["forwarded"], list)
            or len(row["forwarded"]) > 8
            or any(v not in ("primary", "secondary", "unexpected") for v in row["forwarded"])
        ):
            raise CampaignError("invalid DHCP observation")
        counts.update(row["forwarded"])
    expected = {key: counts[key] for key in ("primary", "secondary", "unexpected")}
    if (
        data["gateways"] != expected
        or any(type(n) is not int for n in data["gateways"].values())
        or (counts and not data["resolved"])
    ):
        raise CampaignError("inconsistent DHCP observation")
    return data


def observe(cli):
    lines = select_config(cli.command("show running-config", "exec"))
    try:
        values = status(cli.command("show ip dhcp relay", "exec"))
    except StepError as exc:
        if exc.category != "cli_rejected":
            raise
        values = {"query": "rejected"}
    return {"config": lines, "status": values}


def run(cid, output):
    if not re.fullmatch("[a-f0-9]{64}", cid) or output.exists():
        raise ValueError("expected immutable guest ID and fresh report")
    verify_owned_container(cid)
    report = {"started": datetime.now(timezone.utc).isoformat(), "stages": [], "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        cli.command("terminal length 0", "exec")
        before = select_config(cli.command("show running-config", "exec"))
        if any(line not in IPS for line in before):
            raise CampaignError("expected clean configuration")
        report["before"] = before
        for i, (stage, commands) in enumerate(PLAN.items()):
            entry = {"stage": stage, "accepted": []}
            report["stages"].append(entry)
            cli.command("configure", "global")
            for command in commands:
                mode = (
                    "global"
                    if command in ("exit", "ip routing", DEFAULT, "no " + DEFAULT)
                    else "interface"
                )
                try:
                    cli.command(command, mode, retries=5, retry_delay=3)
                except StepError as exc:
                    entry["failed"] = command
                    entry["category"] = exc.category
                    raise
                entry["accepted"].append(command)
            cli.command("end", "exec")
            time.sleep(10 if i == 0 else 2)
            entry["readback"] = observe(cli)
            if stage != "reset":
                entry["traffic"] = measure(cid, i)
            time.sleep(1)
            entry["repeat"] = observe(cli)
        report["complete"] = True
    finally:
        cli.close()
        report["finished"] = datetime.now(timezone.utc).isoformat()
        with output.open("x") as f:
            json.dump(report, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
