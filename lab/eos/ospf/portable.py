#!/usr/bin/env python3
"""Apply one translated Ethernet OSPFv2 link to a fresh, isolated cEOS guest."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

ROOT = Path(__file__).resolve().parents[3]
PORT = (
    "interface Ethernet1",
    "no switchport",
    "ip address 203.0.113.1/30",
    "ip ospf area 0.0.0.0",
    "ip ospf cost 45",
    "ip ospf network point-to-point",
)
ROUTER = ("router ospf 42", "router-id 192.0.2.1")
CHANGES = (
    ("cost_90", ("ip ospf cost 90",)),
    ("remove_membership", ("no ip ospf area 0.0.0.0",)),
    ("restore", ("ip ospf area 0.0.0.0", "ip ospf cost 45")),
)


def candidate():
    source = (ROOT / "examples/ospf/iosxe.cfg").read_text()
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    model = from_openconfig(data, platform="eos", interface_map={"GigabitEthernet1": "Ethernet1"})
    commands = tuple(
        line.strip()
        for line in translate("eos", model).splitlines()
        if line.strip() not in ("", "!")
    )
    if commands != PORT + ROUTER:
        raise CampaignError("Unexpected translated commands")
    return commands


DEFAULT_LIMIT = "max-lsa 12000"
OVERRIDE = "max-lsa 8000 40 ignore-time 6 ignore-count 3 reset-time 20"


def selected_config(text):
    """Keep approved statements only under their exact parent and reject unknown OSPF settings."""
    selected = []
    scope = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line == "!":
            scope = None
        elif raw == line:
            scope = line if line in (PORT[0], ROUTER[0]) else None
            if scope:
                selected.append(scope)
        elif scope == PORT[0] and line in (*PORT[1:], "ip ospf cost 90"):
            selected.append("   " + line)
        elif scope == ROUTER[0] and line == ROUTER[1]:
            selected.append("   " + line)
        elif scope == ROUTER[0] and line in (DEFAULT_LIMIT, OVERRIDE):
            selected.append("   " + line)
        elif scope and (scope == ROUTER[0] or "ospf" in line or line.startswith("ip address ")):
            raise CampaignError("Unrecognized OSPF configuration")
    return "\n".join(selected) + "\n"


def read(cli, label):
    def snapshot():
        return selected_config(cli.command("show running-config", "exec"))

    limit = OVERRIDE if label == "override" else DEFAULT_LIMIT
    expected = "\n".join((*PORT, *ROUTER, limit))
    if label in {"cost_90", "remove_membership", "short_removal"}:
        expected = expected.replace("cost 45", "cost 90")
    if label == "remove_membership":
        expected = expected.replace(PORT[3] + "\n", "")
    first = snapshot()
    time.sleep(0.6)
    if first != snapshot() or sorted(map(str.strip, first.splitlines())) != sorted(
        expected.splitlines()
    ):
        raise CampaignError("Unexpected OSPF readback")
    return first


def observe(output, status, *, expect_hello):
    if not expect_hello:
        if status != 124 or output.strip():
            raise CampaignError("Expected a quiet link after removing the area")
        return {"seconds_without_ospf": 22}
    if status or not all(
        token in output
        for token in (
            "203.0.113.1 > 224.0.0.5: OSPFv2, Hello,",
            "Router-ID 192.0.2.1, Backbone Area,",
            "Hello Timer 10s, Dead Timer 40s, Mask 255.255.255.252",
        )
    ):
        raise CampaignError("Missing expected backbone Hello on the private Ethernet peer")
    return {
        "type": "OSPFv2 Hello",
        "source": "203.0.113.1",
        "destination": "224.0.0.5",
        "router-id": "192.0.2.1",
        "area": "0.0.0.0",
        "hello": 10,
        "dead": 40,
    }


def hello(cid, *, expect_hello=True):
    result = subprocess.run(
        [
            "docker",
            "exec",
            cid,
            "timeout",
            "22",
            "tcpdump",
            "-p",
            "-nn",
            "-vv",
            "-i",
            "labdata0",
            "-c",
            "1",
            "ip proto 89 and src 203.0.113.1 and dst 224.0.0.5",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if (
        "listening on labdata0" not in result.stderr
        or "0 packets dropped by kernel" not in result.stderr
    ):
        raise CampaignError("Could not verify a clean capture on the private Ethernet peer")
    return observe(result.stdout, result.returncode, expect_hello=expect_hello)


def collect(cli, cid, report):
    commands = candidate()
    cli.command("terminal length 0", "exec")
    cli.command("configure terminal", "global")
    cli.command("ip routing", "global")
    for cmd in commands[: len(PORT)]:
        cli.command(cmd, "interface")
    cli.command("exit", "global")
    for cmd in commands[len(PORT) :]:
        cli.command(cmd, "ospf")
    cli.command("end", "exec")
    report["stages"]["initial"] = read(cli, "initial")
    report["peer"] = {"initial": hello(cid)}
    for label, edits in CHANGES:
        cli.command("configure terminal", "global")
        cli.command(PORT[0], "interface")
        if label == "remove_membership":
            try:
                cli.command("no ip ospf area", "interface")
            except StepError as error:
                if error.category != "cli_rejected" or error.reason not in {
                    "incomplete_command",
                    "invalid_input",
                    "error",
                }:
                    raise
                report["short_removal"] = error.reason
            else:
                raise CampaignError("Unexpected acceptance of unqualified removal")
            cli.command("end", "exec")
            report["stages"]["short_removal"] = read(cli, "short_removal")
            cli.command("configure terminal", "global")
            cli.command(PORT[0], "interface")
        for cmd in edits:
            cli.command(cmd, "interface")
        cli.command("end", "exec")
        report["stages"][label] = read(cli, label)
        if label in {"remove_membership", "restore"}:
            report["peer"][label] = hello(cid, expect_hello=label == "restore")
    for label, command in (("override", OVERRIDE), ("reset", "no max-lsa")):
        cli.command("configure terminal", "global")
        cli.command(ROUTER[0], "ospf")
        cli.command(command, "ospf")
        cli.command("end", "exec")
        report["stages"][label] = read(cli, label)
    report["complete"] = True


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a new isolated lab and capture path")
    verify_owned_container(cid)
    report = {
        "complete": False,
        "network_mode": "none",
        "setup": ["ip routing"],
        "source": "examples/ospf/iosxe.cfg",
        "translated": candidate(),
        "stages": {},
    }
    cli = CampaignCli(cid, time.monotonic() + 240)
    try:
        collect(cli, cid, report)
    finally:
        cli.close()
        with out.open("x") as f:
            json.dump(report, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
